"""Matriz de autorización completa (PRU-01): todas las operaciones de la API con
seis perfiles, contra la política documentada. Si se añade una ruta, esta
prueba obliga a decidir quién puede usarla. Datos ficticios."""

import io
import re
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from src.api.main import app

ADMIN_PW = "Clave-Ficticia-Diagnostico-1"


def login(c, u, p):
    return c.post("/auth/login", json={"username": u, "password": p})


def activar(u, pw):
    c = TestClient(app, raise_server_exceptions=False)
    assert login(c, u, u).status_code == 200, u
    assert c.post("/auth/change-password", json={"new_password": pw}).status_code == 200
    return c


def docx_bytes(texto="Contenido ficticio"):
    from docx import Document
    b = io.BytesIO(); d = Document(); d.add_paragraph(texto); d.save(b); return b.getvalue()


def preparar(admin):
    """Crea dos cursos gemelos. En el curso A todos los recursos reciben id 1; en el B, id 2."""
    login(admin, "admin.diag", ADMIN_PW)
    start = date.today() - timedelta(days=date.today().weekday())
    uni = admin.post("/institutions/universities", json={"name": "U ficticia"}).json()
    fac = admin.post(f"/institutions/universities/{uni['id']}/faculties", json={"name": "F ficticia"}).json()
    spe = admin.post(f"/institutions/faculties/{fac['id']}/specialties", json={"name": "E ficticia"}).json()
    cy = admin.post("/cycles", json={"name": "DIAG", "starts_on": start.isoformat(), "specialty_id": spe["id"]}).json()
    ctx = {"cycle": cy["id"], "start": start}
    for letra, dni in (("A", "43000001"), ("B", "43000002")):
        c = admin.post("/courses", json={"name": f"Curso {letra}", "cycle_id": cy["id"]}).json()["id"]
        t = admin.post("/admin/teachers", json={"dni": dni, "last_names": "Diag", "first_names": letra,
                                               "email": f"doc{letra.lower()}@ficticio.example", "course_ids": [c]}).json()
        tc = activar(dni, f"Docente-{letra}-Diagnostico-01")
        studs = [tc.post(f"/courses/{c}/students", json={"external_ref": f"DG{letra}{i}", "display_name": f"Est {letra}{i}",
                                                         "email": f"dg{letra.lower()}{i}@ficticio.example", "phone_number": "900000000"}).json()
                 for i in (1, 2, 3)]
        ses = tc.post(f"/courses/{c}/class-sessions", json={"topic": "Tema"}).json()
        run = tc.post(f"/courses/{c}/sessions/select", json={"class_session_id": ses["id"], "k": 3, "method": "roulette"}).json()
        parts = tc.post(f"/courses/{c}/decision-runs/{run['decision_run_id']}/participations",
                        json={"participations": [{"student_id": i, "score": 3.0, "present": True, "grade_visible": True,
                                                  "comment": "ok"} for i in run["selected_student_ids"]]}).json()
        ev = tc.post(f"/courses/{c}/evaluations", json={"title": "Práctica"}).json()
        tc.patch(f"/courses/{c}/evaluations/{ev['id']}/students/{studs[0]['id']}", json={"score": 1.5, "feedback": "RESERVADO-EVAL", "grade_visible": False})
        mat = tc.post(f"/courses/{c}/materials", files={"file": ("apunte.docx", docx_bytes(), "x")}).json()
        act = tc.post(f"/courses/{c}/quick-activities", json={"title": "Test", "questions": [{"prompt": "P", "options": ["A", "B"], "correct_option": 0}]}).json()
        act = tc.post(f"/courses/{c}/quick-activities/{act['id']}/publish", json={"duration_minutes": 60}).json()
        draft = tc.post(f"/courses/{c}/group-plans/manual", json={"group_count": 1, "name": "Plan"}).json()
        plan = tc.post(f"/courses/{c}/group-plans/confirm", json={"name": "Plan", "max_group_size": draft["max_group_size"], "groups": draft["groups"]}).json()
        expo = tc.post(f"/courses/{c}/group-expositions", json={"group_name": "G", "group_score": 3, "class_session_id": ses["id"],
                                                                 "members": [{"student_id": studs[0]["id"], "present": True, "score": 3, "position": 1}]}).json()
        sc = activar(f"DG{letra}1", f"Estudiante-{letra}1-Diagnostico")
        part1 = next(p for p in parts if p["student_id"] == studs[0]["id"])
        rq = sc.post("/student/review-requests", json={"participation_id": part1["id"], "reason": "revisión"}).json()
        ctx[letra] = dict(course=c, teacher=tc, teacher_id=t["id"], studs=studs, ses=ses, run=run, parts=parts, ev=ev, mat=mat, act=act,
                          plan=plan, expo=expo, student=sc, rq=rq, part1=part1)
    return ctx


BODIES = {  # cuerpos válidos para operaciones cuya comprobación de rol ocurre dentro del manejador
    ("post", "/cycles"): {"name": "Nuevo ciclo"},
    ("patch", "/cycles/{cycle_id}"): {"name": "Renombrado"},
    ("post", "/courses"): {"name": "Nuevo curso", "cycle_id": 1},
    ("patch", "/courses/{course_id}"): {"name": "Curso renombrado"},
    ("post", "/student/review-requests"): {"participation_id": 1, "reason": "x"},
    ("post", "/student/quick-activities/join"): {"code": "ZZZZZZ"},
    ("post", "/student/quick-activities/{activity_id}/responses"): {"code": "ZZZZZZ", "answers": [{"question_id": 1, "selected_option": 0}]},
    ("post", "/student/quick-activities/{activity_id}/live/answers"): {"question_id": 1, "selected_option": 0},
}
PERFILES = ["anonimo", "estudiante_del_curso", "estudiante_de_otro_curso", "docente_titular", "docente_de_otro_curso", "administrador"]


def cliente(perfil, ctx):
    if perfil == "anonimo":
        return TestClient(app, raise_server_exceptions=False)
    if perfil == "administrador":
        c = TestClient(app, raise_server_exceptions=False); login(c, "admin.diag", ADMIN_PW); return c
    return {"estudiante_del_curso": ctx["A"]["student"], "estudiante_de_otro_curso": ctx["B"]["student"],
            "docente_titular": ctx["A"]["teacher"], "docente_de_otro_curso": ctx["B"]["teacher"]}[perfil]


def esperado(metodo, path, perfil):
    """Política que se deduce del diseño documentado (README y roles). True = debería poder operar."""
    adm, doc_t, doc_o, est, est_o = (perfil == x for x in ("administrador", "docente_titular", "docente_de_otro_curso", "estudiante_del_curso", "estudiante_de_otro_curso"))
    if perfil == "anonimo":
        return path in ("/health", "/ready")
    if path in ("/health", "/ready", "/auth/me", "/methods"):
        return True
    if path.startswith("/admin/") or (path.startswith("/institutions/")):
        return adm
    if path == "/institutions":
        return adm or doc_t or doc_o
    if path.startswith("/student/"):
        return est or est_o
    if path == "/cycles":
        return True if metodo == "GET" else (adm or doc_t or doc_o)
    if path.startswith("/cycles/"):
        return adm                                     # el ciclo 1 lo creó el Administrador
    if path == "/courses":
        return (adm or doc_t or doc_o) if metodo == "GET" else adm   # el docente solo crea en ciclos propios
    if path == "/courses/{course_id}/live-ranking":
        return adm or doc_t or est
    if path.startswith(("/courses/", "/students/", "/class-sessions/")):
        return adm or doc_t
    return False



@pytest.mark.parametrize("perfil", PERFILES)
def test_matriz(perfil, tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/m.db")
    monkeypatch.setenv("ADMIN_USERNAME", "admin.diag")
    monkeypatch.setenv("ADMIN_PASSWORD", ADMIN_PW)
    with TestClient(app) as admin:
        c = cliente(perfil, preparar(admin))
        paths = app.openapi()["paths"]
        ops = sorted(((p, m) for p, o in paths.items() for m in o), key=lambda x: (x[1] == "delete", x[0]))
        errores = []
        for p, m in ops:
            if p in ("/auth/login", "/auth/logout", "/auth/change-password"):
                continue
            url = re.sub(r"\{[^}]+\}", "1", p) + ("?cycle_id=1&student_id=1&week=1" if "weekly" in p else "")
            kw = {} if m in ("get", "delete") else {"json": BODIES.get((m, p), {})}
            code = c.request(m.upper(), url, **kw).status_code
            permitido = esperado(m.upper(), p, perfil)
            denegado = code in (401, 403, 404)
            if permitido and code in (401, 403) or not permitido and not denegado:
                errores.append(f"{m.upper()} {p} = {code}")
        assert len(ops) > 100 and not errores, errores
