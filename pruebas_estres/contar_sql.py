"""Cuenta sentencias SQL por solicitud (SQLite temporal, datos ficticios)."""
import os, sys, tempfile, time, hashlib
sys.path.insert(0, sys.argv[1])
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/c.db"
os.environ["ADMIN_USERNAME"] = "admin.sql"; os.environ["ADMIN_PASSWORD"] = "Clave-Ficticia-Sql-0001"
from fastapi.testclient import TestClient
from sqlalchemy import event
from src.api.main import app
from src.services.auth_service import verify_password, _hash_password
n = {"c": 0}
with TestClient(app) as a:
    eng = app.state.app_context.auth_service._session_factory.engine
    event.listen(eng, "before_cursor_execute", lambda *x: n.__setitem__("c", n["c"] + 1))
    def cnt(label, fn):
        n["c"] = 0; r = fn(); print(f"{label}: {n['c']} sentencias SQL (HTTP {r.status_code})")
    a.post("/auth/login", json={"username": "admin.sql", "password": "Clave-Ficticia-Sql-0001"})
    cy = a.post("/cycles", json={"name": "C", "starts_on": "2026-12-07"}).json()
    co = a.post("/courses", json={"name": "K", "cycle_id": cy["id"]}).json()
    for i in range(50):
        a.post(f"/courses/{co['id']}/students", json={"external_ref": f"S{i:03d}", "display_name": f"E {i}"})
    q = a.post(f"/courses/{co['id']}/quick-activities", json={"title": "Q", "mode": "live", "question_seconds": 30,
        "questions": [{"prompt": "p", "options": ["A", "B"], "correct_option": 0}]}).json()
    q = a.post(f"/courses/{co['id']}/quick-activities/{q['id']}/publish", json={"duration_minutes": 60}).json()
    studs = []
    for i in range(50):
        c = TestClient(app); c.post("/auth/login", json={"username": f"S{i:03d}", "password": f"S{i:03d}"})
        c.post("/auth/change-password", json={"new_password": f"Clave-S{i:03d}-Ficticia"}); c.post("/student/quick-activities/join", json={"code": q["join_code"]}); studs.append(c)
    s = studs[0]
    cnt("GET /health", lambda: s.get("/health"))
    cnt("GET /auth/me (solo autenticación)", lambda: s.get("/auth/me"))
    cnt("Estudiante: sondeo en sala de espera", lambda: s.get(f"/student/quick-activities/{q['id']}/live"))
    cnt("Docente: sondeo en sala de espera (50 participantes)", lambda: a.get(f"/courses/{co['id']}/quick-activities/{q['id']}/live"))
    a.post(f"/courses/{co['id']}/quick-activities/{q['id']}/live/advance")
    cnt("Estudiante: sondeo con pregunta abierta", lambda: s.get(f"/student/quick-activities/{q['id']}/live"))
    cnt("Estudiante: responder", lambda: s.post(f"/student/quick-activities/{q['id']}/live/answers", json={"question_id": q["questions"][0]["id"], "selected_option": 0}))
    a.post(f"/courses/{co['id']}/quick-activities/{q['id']}/live/advance")
    cnt("Estudiante: sondeo en resultados (ranking)", lambda: s.get(f"/student/quick-activities/{q['id']}/live"))
    cnt("Docente: sondeo en resultados", lambda: a.get(f"/courses/{co['id']}/quick-activities/{q['id']}/live"))
h = _hash_password("Clave-Ficticia-Tiempo-01"); t = time.perf_counter()
for _ in range(10): verify_password("Clave-Ficticia-Tiempo-01", h)
print(f"PBKDF2-SHA256 310000 iteraciones: {(time.perf_counter()-t)/10*1000:.0f} ms de CPU por verificación en este equipo")
