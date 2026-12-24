#!/usr/bin/env python3
"""CPU del servidor (ms) y sentencias SQL por petición del quiz en vivo. Datos ficticios, 127.0.0.1.
Uso: costo_por_peticion.py <base_url> <pid> <dsn>"""
import os, sys, time, httpx, psycopg
BASE, PID, DSN = sys.argv[1], int(sys.argv[2]), sys.argv[3]
T = os.sysconf("SC_CLK_TCK")
def cpu():
    p = open(f"/proc/{PID}/stat").read().rsplit(")", 1)[1].split(); return (int(p[11]) + int(p[12])) / T
pg = psycopg.connect(DSN, autocommit=True)
def tx():
    time.sleep(1.1); return pg.execute("select xact_commit+xact_rollback from pg_stat_database where datname=current_database()").fetchone()[0]
a = httpx.Client(base_url=BASE, timeout=60)
a.post("/auth/login", json={"username": "admin.carga", "password": "Clave-Ficticia-Carga-01"})
cy = a.post("/cycles", json={"name": "COSTO", "starts_on": "2026-12-14"}).json()
co = a.post("/courses", json={"name": "Costo", "cycle_id": cy["id"]}).json()["id"]
q = a.post(f"/courses/{co}/quick-activities", json={"title": "Q", "mode": "live", "question_seconds": 120, "questions": [{"prompt": "P", "options": ["A", "B"], "correct_option": 0}]}).json()
q = a.post(f"/courses/{co}/quick-activities/{q['id']}/publish", json={"duration_minutes": 60}).json()
cl = []
for i in range(10):
    r = a.post(f"/courses/{co}/students", json={"external_ref": f"COSTO{i:02d}", "display_name": f"E{i}"}).json()
    c = httpx.Client(base_url=BASE, timeout=60)
    c.post("/auth/login", json={"username": f"COSTO{i:02d}", "password": r["temporary_password"]})
    c.post("/auth/change-password", json={"new_password": f"Clave-Ficticia-{i:02d}-xyz"}); c.post("/student/quick-activities/join", json={"code": q["join_code"]}); cl.append(c)
a.post(f"/courses/{co}/quick-activities/{q['id']}/live/advance")
def medir(nombre, fn, n=600):
    for i in range(30): fn(i)
    t0, c0, w0 = tx(), cpu(), time.time()
    for i in range(n): fn(i)
    c1, w1 = cpu(), time.time(); t1 = tx()
    print(f"{nombre:42s} {1000*(c1-c0)/n:6.2f} ms CPU/petición | {(t1-t0)/n:5.2f} transacciones | {n/(w1-w0):6.0f} pet/s en serie")
medir("GET /health", lambda i: a.get("/health"))
medir("GET /auth/me", lambda i: cl[i % 10].get("/auth/me"))
medir("Sondeo del estudiante", lambda i: cl[i % 10].get(f"/student/quick-activities/{q['id']}/live"))
medir("Sondeo del docente", lambda i: a.get(f"/courses/{co}/quick-activities/{q['id']}/live"))
