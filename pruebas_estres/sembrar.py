#!/usr/bin/env python3
"""Siembra datos ficticios para las pruebas de estrés (vía API, contra 127.0.0.1).
Curso 1: 'clase' con 50 estudiantes y 1 docente. Cursos 2-6: 9 estudiantes y 1 docente cada uno.
Todas las cuentas quedan activadas (clave definitiva = 'Clave-<usuario>-Ficticia-01')."""
import sys, json
from datetime import date, timedelta
import httpx
BASE = sys.argv[1]; OUT = sys.argv[2]
ADMIN = ("admin.carga", "Clave-Ficticia-Carga-01")
def pw(u): return f"Clave-Ficticia-01-{u[::-1]}"
a = httpx.Client(base_url=BASE, timeout=120)
assert a.post("/auth/login", json={"username": ADMIN[0], "password": ADMIN[1]}).status_code == 200
start = date.today() - timedelta(days=date.today().weekday())
cy = a.post("/cycles", json={"name": "ESTRES", "starts_on": start.isoformat()}).json()
datos = {"cycle": cy["id"], "cursos": []}
for n in range(1, 7):
    c = a.post("/courses", json={"name": f"Curso estrés {n}", "cycle_id": cy["id"]}).json()["id"]
    dni = f"4400000{n}"
    td = a.post("/admin/teachers", json={"dni": dni, "last_names": "Estres", "first_names": f"Docente{n}", "email": f"doc{n}@ficticio.example", "course_ids": [c]})
    assert td.status_code == 201
    t = httpx.Client(base_url=BASE, timeout=120)
    t.post("/auth/login", json={"username": dni, "password": td.json().get("temporary_password") or dni}); t.post("/auth/change-password", json={"new_password": pw(dni)})
    alumnos = []
    for i in range(1, (50 if n == 1 else 9) + 1):
        code = f"E{n}X{i:02d}"
        r = t.post(f"/courses/{c}/students", json={"external_ref": code, "display_name": f"Estudiante {code}", "email": f"{code.lower()}@ficticio.example"})
        assert r.status_code == 201, r.text
        s = httpx.Client(base_url=BASE, timeout=120)
        s.post("/auth/login", json={"username": code, "password": r.json().get("temporary_password") or code}); s.post("/auth/change-password", json={"new_password": pw(code)}); s.close()
        alumnos.append({"code": code, "id": r.json()["id"]})
    ses = t.post(f"/courses/{c}/class-sessions", json={"topic": "Tema inicial"}).json()
    run = t.post(f"/courses/{c}/sessions/select", json={"class_session_id": ses["id"], "k": 5, "method": "bayesian_fairness"}).json()
    t.post(f"/courses/{c}/decision-runs/{run['decision_run_id']}/participations",
           json={"participations": [{"student_id": i, "score": 3.5, "present": True, "grade_visible": True} for i in run["selected_student_ids"]]})
    ev = t.post(f"/courses/{c}/evaluations", json={"title": "Práctica 1"}).json()
    for al in alumnos[:10]:
        t.patch(f"/courses/{c}/evaluations/{ev['id']}/students/{al['id']}", json={"score": 4, "grade_visible": True})
    act = t.post(f"/courses/{c}/quick-activities", json={"title": "Test de estrés", "allow_multiple_responses": True,
                 "questions": [{"prompt": f"Pregunta {k}", "options": ["A", "B", "C", "D"], "correct_option": k % 4} for k in range(1, 6)]}).json()
    act = t.post(f"/courses/{c}/quick-activities/{act['id']}/publish", json={"duration_minutes": 240, "allow_multiple_responses": True}).json()
    datos["cursos"].append({"id": c, "docente": dni, "alumnos": alumnos, "sesion": ses["id"], "evaluacion": ev["id"],
                            "actividad": {"id": act["id"], "code": act["join_code"], "preguntas": [q["id"] for q in act["questions"]]}})
json.dump(datos, open(OUT, "w"), indent=1); print("sembrado:", sum(len(c["alumnos"]) for c in datos["cursos"]), "estudiantes,", len(datos["cursos"]), "cursos")
