"""Invalidación de sesiones, permisos y memoria, por HTTP contra un servidor local con PostgreSQL.
Uso: invalidacion.py <base> <dsn> <archivo.json> <fase 1|2>   (entre ambas fases se reinicia el servidor)
Cada caso registra lo observado; `retardo_s` es el tiempo hasta que el acceso dejó de funcionar (tope 130 s)."""
import json, os, pickle, subprocess, sys, time
from datetime import date, timedelta
import httpx, psycopg
BASE, DSN, OUT, FASE = sys.argv[1:5]
EST = OUT + ".estado"
CASOS = json.load(open(OUT)) if FASE == "2" else []
def caso(idn, texto, esperado, obtenido, ok, **k):
    CASOS.append(dict(id=idn, caso=texto, esperado=esperado, obtenido=obtenido, correcto=bool(ok), **k)); print("OK " if ok else "NO ", idn, texto, "->", obtenido, k or "", flush=True)
def nuevo(cookies=None):
    c = httpx.Client(base_url=BASE, timeout=60)
    for k, v in (cookies or {}).items(): c.cookies.set(k, v)
    return c
def entrar(u, p):
    c = nuevo(); r = c.post("/auth/login", json={"username": u, "password": p}); return c, r
def hasta(f, tope=130, paso=.25):
    """Segundos hasta que f() deja de devolver 2xx."""
    t = time.monotonic()
    while time.monotonic() - t < tope:
        if not 200 <= f().status_code < 300: return round(time.monotonic() - t, 2)
        time.sleep(paso)
    return None
pw = lambda u: f"Clave-Ficticia-01-{u[::-1]}"
def cuenta(cr, u):
    r = cr.json(); c, l = entrar(u, r.get("temporary_password") or u); assert l.status_code == 200, l.text
    assert c.post("/auth/change-password", json={"new_password": pw(u)}).status_code == 200; return c
ADM = ("admin.carga", "Clave-Ficticia-Carga-01")
if FASE == "1":
    a, _ = entrar(*ADM)
    cy = a.post("/cycles", json={"name": "INV", "starts_on": (date.today()-timedelta(days=date.today().weekday())).isoformat()}).json()["id"]
    c1, c2 = [a.post("/courses", json={"name": f"Curso {i}", "cycle_id": cy}).json()["id"] for i in (1, 2)]
    def docente(dni, cursos):
        r = a.post("/admin/teachers", json={"dni": dni, "last_names": "Ficticio", "first_names": dni, "email": f"{dni}@ficticio.example", "course_ids": cursos}); return r.json()["id"], cuenta(r, dni)
    t1id, t1 = docente("45000001", [c1, c2]); t2id, t2 = docente("45000002", [c2]); t3id, t3 = docente("45000003", [c2])
    al = {}
    for i in range(1, 7):
        u = f"IV{i:02d}X"; r = t1.post(f"/courses/{c1}/students", json={"external_ref": u, "display_name": f"Estudiante {i}", "email": f"{u.lower()}@ficticio.example"}); al[u] = (r.json()["id"], cuenta(r, u))
    # 1-3 sesiones propias
    s, _ = entrar("IV01X", pw("IV01X")); s.get("/auth/me"); tok = dict(s.cookies); s.post("/auth/logout")
    r = nuevo(tok).get("/auth/me").status_code; caso("I-01", "Cierre de sesión y reutilización de su cookie", 401, r, r == 401)
    s2, _ = entrar("IV01X", pw("IV01X")); s3, _ = entrar("IV01X", pw("IV01X")); s2.get("/auth/me"); s3.get("/auth/me")
    s2.post("/auth/change-password", json={"new_password": "Otra-Clave-Ficticia-77", "current_password": pw("IV01X")})
    r = (s3.get("/auth/me").status_code, s2.get("/auth/me").status_code); caso("I-02", "Cambio de contraseña: otra sesión / sesión que hizo el cambio", "401 / 200", "%d / %d" % r, r == (401, 200))
    r = (entrar("IV01X", pw("IV01X"))[1].status_code, entrar("IV01X", "Otra-Clave-Ficticia-77")[1].status_code); caso("I-03", "Ingreso con la contraseña anterior / con la nueva", "401 / 200", "%d / %d" % r, r == (401, 200))
    sid, sc = al["IV02X"]; sc.get("/auth/me"); rr = t1.post(f"/students/{sid}/reset-password"); r = sc.get("/auth/me").status_code
    caso("I-04", "Restablecimiento de la contraseña de un estudiante con sesión abierta", 401, r, r == 401 and rr.status_code == 200)
    t2.get("/courses"); a.post(f"/admin/teachers/{t2id}/reset-password"); r = t2.get("/courses").status_code; caso("I-05", "Restablecimiento de la contraseña de un docente con sesión abierta", 401, r, r == 401)
    t3.get("/courses"); a.patch(f"/admin/teachers/{t3id}/status", json={"active": False}); r = t3.get("/courses").status_code
    a.patch(f"/admin/teachers/{t3id}/status", json={"active": True}); r2 = t3.get("/courses").status_code
    caso("I-06", "Baja de un docente / misma sesión después de reactivarlo", "401 / 401", f"{r} / {r2}", (r, r2) == (401, 401))
    r0 = t1.get(f"/courses/{c2}/students").status_code; a.put(f"/admin/teachers/{t1id}/courses", json={"course_ids": [c1]}); r = t1.get(f"/courses/{c2}/students").status_code
    caso("P-01", "Retiro de un curso asignado al docente: antes / después", "200 / 403 o 404", f"{r0} / {r}", r0 == 200 and r in (403, 404))
    # cuestionario
    def quiz(n=3):
        q = t1.post(f"/courses/{c1}/quick-activities", json={"title": "Quiz", "mode": "live", "question_seconds": 120, "questions": [{"prompt": f"P{k}", "options": ["A", "B", "C", "D"], "correct_option": 1} for k in range(n)]}).json()
        return t1.post(f"/courses/{c1}/quick-activities/{q['id']}/publish", json={"duration_minutes": 60}).json()
    q = quiz(); LT, LS = f"/courses/{c1}/quick-activities/{q['id']}/live", f"/student/quick-activities/{q['id']}/live"
    for u in ("IV03X", "IV04X", "IV05X", "IV06X"): assert al[u][1].post("/student/quick-activities/join", json={"code": q["join_code"]}).status_code == 200
    preg = t1.post(LT + "/advance").json()["question"]["id"] 
    e3, e4, e5, e6 = [al[u][1] for u in ("IV03X", "IV04X", "IV05X", "IV06X")]
    for e in (e3, e4, e5, e6): e.get(LS)
    r = [e3.post(LS + "/answers", json={"question_id": preg, "selected_option": 1}).status_code for _ in range(2)]; caso("Q-01", "Respuesta / repetición de la respuesta", "201 / 409", "%d / %d" % tuple(r), r == [201, 409])
    t1.patch(f"/students/{al['IV04X'][0]}", json={"active": False})
    ra = e4.post(LS + "/answers", json={"question_id": preg, "selected_option": 1}).status_code
    caso("Q-02", "Respuesta de un estudiante retirado del curso durante el cuestionario", "403 o 404", ra, ra in (403, 404))
    d = hasta(lambda: e4.get(LS), paso=1); caso("Q-03", "Consulta del cuestionario por el estudiante retirado", "Rechazo inmediato", "Rechazo tras %s s" % d, d is not None and d < 1, retardo_s=d)
    t1.post(LT + "/advance"); n = t1.post(LT + "/advance").json(); p2 = n["question"]["id"]
    r = e5.post(LS + "/answers", json={"question_id": preg, "selected_option": 1}).status_code; caso("Q-04", "Respuesta a una pregunta ya cerrada", 409, r, r == 409)
    r = e5.get(LS).json(); caso("Q-05", "El estudiante ve la pregunta nueva después de avanzar", 2, r["position"], r["position"] == 2)
    t1.post(f"/courses/{c1}/quick-activities/{q['id']}/close"); g = e5.get(LS).json(); r = e5.post(LS + "/answers", json={"question_id": p2, "selected_option": 1}).status_code
    caso("Q-06", "Cierre de la actividad: fase mostrada / respuesta posterior", "finished / 409", f"{g['phase']} / {r}", g["phase"] == "finished" and r == 409)
    # cambios desde otro proceso
    if os.path.exists("scripts/create_admin.py"):
        b, _ = entrar(*ADM); b.get("/auth/me")
        cod = "import sys; sys.path.insert(0,'.'); from scripts.create_admin import *; print(set_admin(build_session_factory(sys.argv[1]), 'admin.carga', 'Clave-Ficticia-Carga-01'))"
        print(subprocess.run([sys.executable, "-c", cod, DSN_URL := "postgresql+psycopg://auditor@127.0.0.1:55432/" + DSN.split("dbname=")[1]], capture_output=True, text=True, check=True).stdout.strip())
        d = hasta(lambda: b.get("/auth/me")); caso("I-07", "Restablecimiento del administrador desde el guion de servidor", "Rechazo en 30 s como máximo", "Rechazo tras %s s" % d, d is not None and d <= 31, retardo_s=d)
    with psycopg.connect(DSN, autocommit=True) as cx:
        e6.get("/auth/me"); cx.execute("delete from auth_sessions where user_id=(select id from users where username='IV06X')")
    d = hasta(lambda: e6.get("/auth/me")); caso("I-08", "Sesión eliminada directamente en la base de datos", "Rechazo en 30 s como máximo", "Rechazo tras %s s" % d, d is not None and d <= 31, retardo_s=d)
    # estado previo al reinicio
    q2 = quiz(); L2 = f"/courses/{c1}/quick-activities/{q2['id']}/live"; S2 = f"/student/quick-activities/{q2['id']}/live"
    e3.post("/student/quick-activities/join", json={"code": q2["join_code"]}); p = t1.post(L2 + "/advance").json()["question"]["id"]; e3.post(S2 + "/answers", json={"question_id": p, "selected_option": 1})
    x, _ = entrar("IV05X", pw("IV05X")); x.get("/auth/me"); xt = dict(x.cookies); x.post("/auth/logout")
    f = [entrar("IV03X", "clave-incorrecta")[1].status_code for _ in range(6)]
    pickle.dump(dict(t=dict(t1.cookies), e=dict(e3.cookies), x=xt, S2=S2, L2=L2, p=p, f=f), open(EST, "wb"))
else:
    s = pickle.load(open(EST, "rb")); t, e, x = nuevo(s["t"]), nuevo(s["e"]), nuevo(s["x"])
    r = (t.get("/auth/me").status_code, x.get("/auth/me").status_code); caso("R-01", "Reinicio: sesión vigente / sesión cerrada antes del reinicio", "200 / 401", "%d / %d" % r, r == (200, 401))
    g = e.get(s["S2"]).json(); caso("R-02", "Reinicio durante un cuestionario: pregunta y respuesta conservadas", "1 / True", f"{g['position']} / {g['answered']}", g["position"] == 1 and g["answered"])
    r = e.post(s["S2"] + "/answers", json={"question_id": s["p"], "selected_option": 1}).status_code; caso("R-03", "Repetición de la respuesta después del reinicio", 409, r, r == 409)
    r = entrar("IV03X", "clave-incorrecta")[1].status_code; caso("R-04", "Límite de intentos: último código antes / después del reinicio", "429 / 429", f"{s['f'][-1]} / {r}", s["f"][-1] == 429 and r == 429)
    os.remove(EST)
json.dump(CASOS, open(OUT, "w"), ensure_ascii=False, indent=1)
