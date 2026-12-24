#!/usr/bin/env python3
"""Prueba de carga local — clase de N estudiantes + 1 docente en un quiz en vivo.

Auditoría Lobo Feroz. Solo datos ficticios; solo contra 127.0.0.1.

Reproduce el patrón real de la interfaz (src/api/static/live-quiz.js):
  * docente: GET .../live cada 1,0 s
  * estudiante: GET /student/quick-activities/{id}/live cada 1,5 s
y las tres fases de una clase: (1) primer ingreso de todos a la vez (login con
clave inicial + cambio de clave), (2) unirse con el código, (3) quiz en vivo.

Uso:
  python carga_quiz_en_vivo.py --base http://127.0.0.1:58000 --pid <PID uvicorn> \
      --students 50 --out resultado.json --pg "host=127.0.0.1 port=55432 user=auditor dbname=lobo_carga"
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import statistics
import time
from collections import defaultdict
from datetime import date, timedelta

import httpx

ADMIN_USER = "admin.carga"
ADMIN_PW = os.environ.get("CARGA_ADMIN_PW", "Clave-Ficticia-Carga-01")
QUESTION_SECONDS = 10
REVEAL_SECONDS = 4
N_QUESTIONS = 5

LAT: dict[str, list[float]] = defaultdict(list)
ERR: dict[str, list[str]] = defaultdict(list)
T_REQ: list[tuple[float, str]] = []


async def call(client: httpx.AsyncClient, label: str, method: str, url: str, ok=(200, 201, 204), **kw):
    t0 = time.perf_counter()
    try:
        r = await client.request(method, url, **kw)
        dt = (time.perf_counter() - t0) * 1000
        LAT[label].append(dt)
        T_REQ.append((time.time(), label))
        if r.status_code not in ok:
            ERR[label].append(f"{r.status_code}")
        return r
    except Exception as exc:  # timeouts, conexiones rechazadas
        LAT[label].append((time.perf_counter() - t0) * 1000)
        ERR[label].append(type(exc).__name__)
        return None


def pct(values, p):
    if not values:
        return None
    values = sorted(values)
    k = min(len(values) - 1, max(0, round(p / 100 * (len(values) - 1))))
    return round(values[k], 1)


def proc_sample(pid: int):
    try:
        with open(f"/proc/{pid}/stat") as f:
            parts = f.read().rsplit(")", 1)[1].split()
        ticks = int(parts[11]) + int(parts[12])  # utime + stime
        with open(f"/proc/{pid}/status") as f:
            status = f.read()
        rss = int(next(l for l in status.splitlines() if l.startswith("VmRSS")).split()[1])
        hwm = int(next(l for l in status.splitlines() if l.startswith("VmHWM")).split()[1])
        threads = int(next(l for l in status.splitlines() if l.startswith("Threads")).split()[1])
        return ticks / os.sysconf("SC_CLK_TCK"), rss / 1024, hwm / 1024, threads
    except Exception:
        return None


async def monitor(pid: int, pg_dsn: str | None, samples: list, stop: asyncio.Event):
    conn = None
    if pg_dsn:
        import psycopg
        conn = await psycopg.AsyncConnection.connect(pg_dsn, autocommit=True)
    while not stop.is_set():
        s = proc_sample(pid)
        db_conn = db_active = xact = None
        if conn is not None:
            cur = await conn.execute(
                "select count(*), count(*) filter (where state <> 'idle') from pg_stat_activity "
                "where datname = current_database() and pid <> pg_backend_pid()")
            db_conn, db_active = await cur.fetchone()
            cur = await conn.execute(
                "select xact_commit + xact_rollback from pg_stat_database where datname = current_database()")
            (xact,) = await cur.fetchone()
        samples.append(dict(t=time.time(), cpu_s=s[0] if s else None, rss_mb=s[1] if s else None,
                            hwm_mb=s[2] if s else None, threads=s[3] if s else None,
                            db_conn=db_conn, db_active=db_active, xact=xact))
        try:
            await asyncio.wait_for(stop.wait(), timeout=0.5)
        except asyncio.TimeoutError:
            pass
    if conn is not None:
        await conn.close()


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--pid", type=int, required=True)
    ap.add_argument("--students", type=int, default=50)
    ap.add_argument("--out", required=True)
    ap.add_argument("--pg", default=None)
    ap.add_argument("--label", default="")
    ap.add_argument("--timeout", type=float, default=60.0)
    args = ap.parse_args()
    random.seed(2026)
    limits = httpx.Limits(max_connections=None, max_keepalive_connections=None)
    mk = lambda: httpx.AsyncClient(base_url=args.base, timeout=args.timeout, limits=limits)

    samples: list = []
    stop = asyncio.Event()
    mon = asyncio.create_task(monitor(args.pid, args.pg, samples, stop))
    phases: dict[str, dict] = {}
    marks: dict[str, tuple[float, float]] = {}

    # ---------------- preparación (no se mide) ----------------
    admin, teacher = mk(), mk()
    r = await admin.post("/auth/login", json={"username": ADMIN_USER, "password": ADMIN_PW})
    assert r.status_code == 200, r.text
    start = date.today() - timedelta(days=date.today().weekday())
    cycle = (await admin.post("/cycles", json={"name": "CARGA", "starts_on": start.isoformat()})).json()
    course = (await admin.post("/courses", json={"name": "Curso de carga", "cycle_id": cycle["id"]})).json()
    t = await admin.post("/admin/teachers", json={"dni": "41000001", "last_names": "Carga", "first_names": "Docente",
                                                  "email": "docente.carga@ficticio.example",
                                                  "course_ids": [course["id"]]})
    assert t.status_code == 201, t.text
    await teacher.post("/auth/login", json={"username": "41000001", "password": t.json().get("temporary_password") or "41000001"})
    await teacher.post("/auth/change-password", json={"new_password": "Docente-Carga-Ficticio-01"})
    claves: dict = {}
    codes = [f"CARGA{i:03d}" for i in range(1, args.students + 1)]
    for code in codes:
        rr = await teacher.post(f"/courses/{course['id']}/students",
                                json={"external_ref": code, "display_name": f"Estudiante {code}",
                                      "email": f"{code.lower()}@ficticio.example"})
        assert rr.status_code == 201, rr.text
        claves[code] = rr.json().get("temporary_password") or code
    questions = [{"prompt": f"Pregunta ficticia {i}", "options": ["A", "B", "C", "D"], "correct_option": i % 4}
                 for i in range(1, N_QUESTIONS + 1)]
    quiz = (await teacher.post(f"/courses/{course['id']}/quick-activities",
                               json={"title": "Quiz de carga", "mode": "live",
                                     "question_seconds": QUESTION_SECONDS, "questions": questions})).json()
    quiz = (await teacher.post(f"/courses/{course['id']}/quick-activities/{quiz['id']}/publish",
                               json={"duration_minutes": 60})).json()
    live_t = f"/courses/{course['id']}/quick-activities/{quiz['id']}/live"
    live_s = f"/student/quick-activities/{quiz['id']}/live"
    students = [mk() for _ in codes]
    await asyncio.sleep(1.0)
    idle = proc_sample(args.pid)

    # ---------------- fase 1: primer ingreso simultáneo ----------------
    async def first_login(c, code):
        r = await call(c, "login", "POST", "/auth/login", json={"username": code, "password": claves[code]})
        if r is not None and r.status_code == 200:
            await call(c, "cambio_clave", "POST", "/auth/change-password",
                       json={"new_password": f"Clave-Ficticia-01-{code[::-1]}"})
            await call(c, "auth_me", "GET", "/auth/me")

    t0 = time.time()
    await asyncio.gather(*(first_login(c, code) for c, code in zip(students, codes)))
    marks["1_primer_ingreso"] = (t0, time.time())

    # ---------------- fase 2: unirse con el código ----------------
    t0 = time.time()
    await asyncio.gather(*(call(c, "unirse", "POST", "/student/quick-activities/join",
                                json={"code": quiz["join_code"]}) for c in students))
    marks["2_unirse"] = (t0, time.time())

    # ---------------- fase 3: quiz en vivo ----------------
    state = {"phase": "lobby", "question_id": None, "position": 0, "done": False}
    QIDS = [q["id"] for q in quiz["questions"]]
    vista: dict = {}      # (estudiante, pregunta) -> la vio abierta
    envio: dict = {}      # (estudiante, pregunta) -> (código HTTP, detalle)
    sin_sesion = set()

    async def teacher_loop():
        while not state["done"]:
            t_start = time.perf_counter()
            r = await call(teacher, "docente_sondeo", "GET", live_t)
            if r is not None and r.status_code == 200:
                body = r.json()
                state["phase"] = body["phase"]
                state["position"] = body["position"]
                state["question_id"] = body["question"]["id"] if body.get("question") else None
            await asyncio.sleep(max(0.0, 1.0 - (time.perf_counter() - t_start)))

    async def student_loop(c, idx):
        await asyncio.sleep(random.random() * 1.5)
        answered = set()
        answer_at = {}
        while not state["done"]:
            t_start = time.perf_counter()
            r = await call(c, "estudiante_sondeo", "GET", live_s)
            if r is not None and r.status_code in (401, 403):
                sin_sesion.add(idx)
            if r is not None and r.status_code == 200:
                body = r.json()
                q = body.get("question")
                if body["phase"] == "question" and q:
                    vista[(idx, q["id"])] = True
                if body["phase"] == "question" and q and q["id"] not in answered:
                    due = answer_at.setdefault(q["id"], time.time() + random.uniform(0.5, QUESTION_SECONDS - 3))
                    if time.time() >= due:
                        answered.add(q["id"])
                        ra = await call(c, "responder", "POST", f"{live_s}/answers", ok=(201, 409),
                                        json={"question_id": q["id"], "selected_option": random.randrange(4)})
                        if ra is None:
                            envio[(idx, q["id"])] = ("sin respuesta", "")
                        else:
                            det = ra.json().get("detail", "") if ra.status_code != 201 else ""
                            envio[(idx, q["id"])] = (ra.status_code, det)
            await asyncio.sleep(max(0.0, 1.5 - (time.perf_counter() - t_start)))

    t0 = time.time()
    loops = [asyncio.create_task(teacher_loop())] + [asyncio.create_task(student_loop(c, i))
                                                     for i, c in enumerate(students)]
    await asyncio.sleep(3)  # sala de espera
    for _ in range(N_QUESTIONS):
        await call(teacher, "docente_avanzar", "POST", live_t + "/advance")   # abre pregunta
        await asyncio.sleep(QUESTION_SECONDS + 0.5)                            # tiempo agotado -> reveal
        await asyncio.sleep(REVEAL_SECONDS)
    fin = await call(teacher, "docente_finalizar", "POST", live_t + "/advance")
    await asyncio.sleep(3)  # podio
    state["done"] = True
    await asyncio.gather(*loops, return_exceptions=True)
    marks["3_quiz_en_vivo"] = (t0, time.time())

    clasif = {"aceptada": 0, "rechazada_fuera_de_plazo": 0, "rechazada_otro_motivo": 0, "enviada_sin_respuesta": 0,
              "no_enviada_sin_sesion": 0, "no_enviada_nunca_vio_la_pregunta": 0, "no_enviada_pregunta_cerrada_antes": 0}
    motivos: dict = {}
    for i in range(len(students)):
        for qid in QIDS:
            e = envio.get((i, qid))
            if e is None:
                k = ("no_enviada_sin_sesion" if i in sin_sesion else
                     "no_enviada_pregunta_cerrada_antes" if vista.get((i, qid)) else "no_enviada_nunca_vio_la_pregunta")
            else:
                k = {201: "aceptada", 409: "rechazada_fuera_de_plazo", "sin respuesta": "enviada_sin_respuesta"}.get(e[0], "rechazada_otro_motivo")
                if e[1]: motivos[f"{e[0]} {e[1]}"] = motivos.get(f"{e[0]} {e[1]}", 0) + 1
            clasif[k] += 1
    results = (await teacher.get(f"/courses/{course['id']}/quick-activities/{quiz['id']}/results")).json()
    stop.set()
    await mon
    for c in students + [admin, teacher]:
        await c.aclose()

    # ---------------- consolidación ----------------
    def window(a, b):
        w = [s for s in samples if a <= s["t"] <= b and s["cpu_s"] is not None]
        if len(w) < 2:
            return {}
        dur = w[-1]["t"] - w[0]["t"]
        out = dict(duracion_s=round(b - a, 1),
                   cpu_s=round(w[-1]["cpu_s"] - w[0]["cpu_s"], 2),
                   cpu_nucleos_promedio=round((w[-1]["cpu_s"] - w[0]["cpu_s"]) / dur, 3) if dur else None,
                   rss_max_mb=round(max(s["rss_mb"] for s in w), 1),
                   hilos_max=max(s["threads"] for s in w))
        if w[0]["db_conn"] is not None:
            out.update(bd_conexiones_max=max(s["db_conn"] for s in w),
                       bd_activas_max=max(s["db_active"] for s in w),
                       bd_transacciones=w[-1]["xact"] - w[0]["xact"],
                       bd_transacciones_por_s=round((w[-1]["xact"] - w[0]["xact"]) / dur, 1) if dur else None)
        n = sum(1 for t, _ in T_REQ if a <= t <= b)
        out.update(solicitudes=n, solicitudes_por_s=round(n / (b - a), 1))
        return out

    for name, (a, b) in marks.items():
        phases[name] = window(a, b)
    endpoints = {}
    for label, vals in LAT.items():
        endpoints[label] = dict(n=len(vals), errores=len(ERR[label]), tipos_error=sorted(set(ERR[label])),
                                p50_ms=pct(vals, 50), p95_ms=pct(vals, 95), p99_ms=pct(vals, 99),
                                max_ms=round(max(vals), 1), media_ms=round(statistics.mean(vals), 1))
    total = sum(len(v) for v in LAT.values())
    errors = sum(len(v) for v in ERR.values())
    answered = sum(s["answered_count"] for s in results.get("students", []))
    out = dict(etiqueta=args.label, estudiantes=args.students, preguntas=N_QUESTIONS,
               segundos_por_pregunta=QUESTION_SECONDS,
               reposo=dict(rss_mb=round(idle[1], 1), hilos=idle[3]) if idle else None,
               memoria_pico_mb=round(max(s["hwm_mb"] for s in samples if s["hwm_mb"]), 1),
               total_solicitudes=total, total_errores=errors,
               tasa_error_pct=round(100 * errors / total, 2) if total else None,
               quiz_finalizado=bool(fin is not None and fin.status_code == 200),
               participantes_registrados=results.get("respondent_count"),
               respuestas_registradas=answered, respuestas_esperadas=args.students * N_QUESTIONS,
               clasificacion_respuestas=clasif, motivos_de_rechazo=motivos,
               aceptadas_no_persistidas=clasif["aceptada"] - answered,
               fases=phases, endpoints=endpoints)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    asyncio.run(main())
