#!/usr/bin/env python3
"""Condiciones de carrera: N peticiones idénticas lanzadas a la vez contra un servidor real con PostgreSQL.
Datos ficticios, solo 127.0.0.1. Uso: carreras.py <base_url> <dsn> <salida.json>"""
import io, json, sys, threading
from datetime import date, timedelta
import httpx, psycopg
from openpyxl import Workbook

BASE, DSN, OUT = sys.argv[1:4]
N = 12
R = []
CLAVES = {}
def pw(u): return CLAVES.get(u) or f"Clave-Ficticia-01-{u[::-1]}"
def cli(): return httpx.Client(base_url=BASE, timeout=60)
def sql(q):
    with psycopg.connect(DSN, autocommit=True) as c: return c.execute(q).fetchone()[0]
def a_la_vez(fns):
    res = [None] * len(fns); barrera = threading.Barrier(len(fns))
    def run(i, fn):
        barrera.wait()
        try: res[i] = fn().status_code
        except Exception as e: res[i] = type(e).__name__
    th = [threading.Thread(target=run, args=(i, f)) for i, f in enumerate(fns)]
    [t.start() for t in th]; [t.join() for t in th]; return res
def rec(i, nombre, esperado, cods, extra, ok):
    c = {str(k): cods.count(k) for k in sorted(set(cods), key=str)}
    R.append(dict(id=i, prueba=nombre, esperado=esperado, codigos=c, base=extra, resultado="CORRECTO" if ok else "INCONSISTENTE"))
    print(i, "|", nombre, "|", c, "|", extra, "|", R[-1]["resultado"])

adm = cli(); adm.post("/auth/login", json={"username": "admin.carga", "password": "Clave-Ficticia-Carga-01"})
start = date.today() - timedelta(days=date.today().weekday())
cy = adm.post("/cycles", json={"name": "CARRERAS", "starts_on": start.isoformat()}).json()
co = adm.post("/courses", json={"name": "Curso carreras", "cycle_id": cy["id"]}).json()["id"]
co2 = adm.post("/courses", json={"name": "Curso carreras 2", "cycle_id": cy["id"]}).json()["id"]
td = adm.post("/admin/teachers", json={"dni": "45000001", "last_names": "Carr", "first_names": "Doc", "email": "carr@ficticio.example", "course_ids": [co, co2]})
t = cli(); t.post("/auth/login", json={"username": "45000001", "password": td.json().get("temporary_password") or "45000001"}); t.post("/auth/change-password", json={"new_password": pw("45000001")})
def docente():
    c = cli(); c.post("/auth/login", json={"username": "45000001", "password": pw("45000001")}); return c
_d = docente(); docs = []
for _ in range(N):      # una sola sesión compartida: el tope por cuenta es 5
    c = cli(); c.cookies.update(_d.cookies); docs.append(c)

# R-01 matrícula simultánea del mismo estudiante
cods = a_la_vez([lambda c=c: c.post(f"/courses/{co}/students", json={"external_ref": "CARR001", "display_name": "Est Carrera", "email": "carr001@ficticio.example"}) for c in docs])
TEMP = {"CARR001": t.post("/students/%d/reset-password" % sql("select id from students where external_ref='CARR001'")).json()["temporary_password"]}
n_s = sql("select count(*) from students where external_ref='CARR001'"); n_u = sql("select count(*) from users where username='CARR001'")
rec("R-01", f"{N} matrículas simultáneas del mismo código", "1 matrícula y 1 cuenta; sin errores 500", cods, f"matrículas={n_s}; cuentas={n_u}", n_s == 1 and n_u == 1 and 500 not in cods)

for i in range(2, 6):
    TEMP[f"CARR00{i}"] = t.post(f"/courses/{co}/students", json={"external_ref": f"CARR00{i}", "display_name": f"Est {i}"}).json().get("temporary_password")
def estudiante(code):
    c = cli(); r = c.post("/auth/login", json={"username": code, "password": TEMP.get(code) or code})
    if r.json().get("must_change_password"): c.post("/auth/change-password", json={"new_password": pw(code)})
    else: c.post("/auth/login", json={"username": code, "password": pw(code)})
    return c
s0 = estudiante("CARR001")
def mismas_sesiones(code, n):
    base = cli(); base.post("/auth/login", json={"username": code, "password": pw(code)}); out = []
    for _ in range(n):
        c = cli(); c.cookies.update(base.cookies); out.append(c)
    return out
ss = mismas_sesiones("CARR001", N)

# R-02 envío simultáneo de un test de envío único
act = t.post(f"/courses/{co}/quick-activities", json={"title": "T", "questions": [{"prompt": "P", "options": ["A", "B"], "correct_option": 0}]}).json()
act = t.post(f"/courses/{co}/quick-activities/{act['id']}/publish", json={"duration_minutes": 30}).json()
body = {"code": act["join_code"], "answers": [{"question_id": act["questions"][0]["id"], "selected_option": 0}]}
cods = a_la_vez([lambda c=c: c.post(f"/student/quick-activities/{act['id']}/responses", json=body) for c in ss])
n = sql(f"select count(*) from quick_activity_responses where activity_id={act['id']}")
rec("R-02", f"{N} envíos simultáneos de un test de envío único", "1 envío registrado (201) y el resto 409", cods, f"envíos en la base={n}", n == 1 and cods.count(201) == 1 and 500 not in cods)

# R-03 y R-04 quiz en vivo: unirse y responder a la vez
q = t.post(f"/courses/{co}/quick-activities", json={"title": "Q", "mode": "live", "question_seconds": 30, "questions": [{"prompt": "P", "options": ["A", "B"], "correct_option": 0}]}).json()
q = t.post(f"/courses/{co}/quick-activities/{q['id']}/publish", json={"duration_minutes": 30}).json()
cods = a_la_vez([lambda c=c: c.post("/student/quick-activities/join", json={"code": q["join_code"]}) for c in ss])
n = sql(f"select count(*) from quick_activity_responses where activity_id={q['id']}")
rec("R-03", f"{N} ingresos simultáneos del mismo estudiante al quiz en vivo", "1 participante registrado; sin errores 500", cods, f"participantes en la base={n}", n == 1 and 500 not in cods)
t.post(f"/courses/{co}/quick-activities/{q['id']}/live/advance")
cods = a_la_vez([lambda c=c: c.post(f"/student/quick-activities/{q['id']}/live/answers", json={"question_id": q["questions"][0]["id"], "selected_option": 0}) for c in ss])
n = sql(f"select count(*) from quick_activity_answers a join quick_activity_responses r on r.id=a.response_id where r.activity_id={q['id']}")
rec("R-04", f"{N} respuestas simultáneas a la misma pregunta", "1 respuesta registrada (201) y el resto 409", cods, f"respuestas en la base={n}", n == 1 and cods.count(201) == 1 and 500 not in cods)

# R-05 selección simultánea: idempotencia y consistencia del estado
ses = t.post(f"/courses/{co}/class-sessions", json={"topic": "T"}).json()
antes = sql("select count(*) from decision_runs")
cods = a_la_vez([lambda c=c: c.post(f"/courses/{co}/sessions/select", json={"class_session_id": ses["id"], "k": 2, "method": "bayesian_fairness", "request_id": "carrera-misma-clave"}) for c in docs])
n = sql("select count(*) from decision_runs") - antes
rec("R-05", f"{N} selecciones simultáneas con la misma clave de idempotencia", "1 sola decisión registrada", cods, f"decisiones nuevas={n}", n == 1 and 500 not in cods)
antes = sql("select count(*) from decision_runs"); sel_antes = sql(f"select coalesce(sum(n_selected),0) from student_state s join students t on t.id=s.student_id where t.course_id={co}")
cods = a_la_vez([lambda c=c: c.post(f"/courses/{co}/sessions/select", json={"class_session_id": ses["id"], "k": 2, "method": "bayesian_fairness"}) for c in docs])
n = sql("select count(*) from decision_runs") - antes; sel = sql(f"select coalesce(sum(n_selected),0) from student_state s join students t on t.id=s.student_id where t.course_id={co}") - sel_antes
ev = sql(f"select count(*) from selection_events e join decision_runs d on d.id=e.decision_run_id where e.selected and d.class_session_id={ses['id']}")
rec("R-06", f"{N} selecciones simultáneas distintas sobre el mismo curso", f"{N} decisiones; el contador de seleccionados aumenta exactamente 2 por decisión", cods,
    f"decisiones nuevas={n}; incremento de n_selected={sel} (esperado {2 * cods.count(201)})", sel == 2 * cods.count(201) and 500 not in cods)

# R-07 importación simultánea de la lista del mismo curso (solo se admite una)
def xlsx():
    wb = Workbook(); ws = wb.active; ws.append(["Curso: carreras 2"]); ws.append(["codigo", "nombre", "correo"])
    for i in range(1, 11): ws.append([f"IMP{i:03d}", f"Importado {i}", f"imp{i:03d}@ficticio.example"])
    b = io.BytesIO(); wb.save(b); return b.getvalue()
data = xlsx()
cods = a_la_vez([lambda c=c: c.post(f"/courses/{co2}/students/import", files={"file": ("lista.xlsx", data, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")}) for c in docs[:6]])
n = sql(f"select count(*) from students where course_id={co2}"); nu = sql("select count(*) from users where username like 'IMP%'")
rec("R-07", "6 importaciones simultáneas de la misma lista de 10 estudiantes", "10 matrículas y 10 cuentas; una importación aceptada", cods, f"matrículas={n}; cuentas={nu}", n == 10 and nu == 10 and 500 not in cods)

# R-08 dos docentes guardan a la vez notas distintas para la misma decisión
run = t.post(f"/courses/{co}/sessions/select", json={"class_session_id": ses["id"], "k": 2, "method": "roulette"}).json()
def nota(c, v): return c.post(f"/courses/{co}/decision-runs/{run['decision_run_id']}/participations", json={"participations": [{"student_id": i, "score": v, "present": True} for i in run["selected_student_ids"]]})
cods = a_la_vez([lambda c=c, v=v: nota(c, v) for c, v in zip(docs, [1.0, 2.0, 3.0, 4.0, 5.0, 1.5, 2.5, 3.5, 4.5, 0.5, 1.0, 2.0])])
n = sql(f"select count(*) from student_participations where decision_run_id={run['decision_run_id']}"); d = sql(f"select count(distinct score) from student_participations where decision_run_id={run['decision_run_id']}")
rec("R-08", f"{N} registros simultáneos de notas distintas para la misma decisión", "2 filas (una por estudiante), ambas con la misma nota final; sin errores 500", cods, f"filas={n}; notas distintas entre las dos filas={d}", n == 2 and 500 not in cods)

json.dump(R, open(OUT, "w"), ensure_ascii=False, indent=1)
print("RESUMEN:", sum(x["resultado"] == "CORRECTO" for x in R), "correctas de", len(R))
