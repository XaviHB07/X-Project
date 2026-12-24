"""Escenarios de uso real de Lobo Feroz para Locust (datos ficticios, solo 127.0.0.1).

ESCENARIO=clase : 50 estudiantes de un mismo curso (una misma red) + su docente.
ESCENARIO=mixto : 45 estudiantes repartidos en 5 cursos + 5 docentes.
Tiempos de espera entre acciones: 2-6 s (estudiante) y 3-8 s (docente), propios de una navegación humana.
"""
import json, os, random, itertools, threading
from locust import HttpUser, task, between, events

D = json.load(open(os.environ["SEMILLA"]))
ESC = os.environ.get("ESCENARIO", "clase")
def pw(u): return f"Clave-Ficticia-01-{u[::-1]}"
cursos = D["cursos"][:1] if ESC == "clase" else D["cursos"][1:]
_alumnos = itertools.cycle([(c, a) for c in cursos for a in c["alumnos"]])
_docentes = itertools.cycle(cursos)
_lock = threading.Lock()

class Estudiante(HttpUser):
    weight = 50 if ESC == "clase" else 9
    wait_time = between(2, 6)
    def on_start(self):
        with _lock: self.c, self.a = next(_alumnos)
        with self.client.post("/auth/login", json={"username": self.a["code"], "password": pw(self.a["code"])}, name="E01 inicio de sesión", catch_response=True) as r:
            if r.status_code != 200: r.failure(f"login {r.status_code}")
        self.client.get("/auth/me", name="E02 identidad")
    def on_stop(self):
        self.client.post("/auth/logout", name="E12 cierre de sesión")
    @task(4)
    def cursos(self): self.client.get("/student/courses", name="E03 mis cursos")
    @task(3)
    def semanas(self): self.client.get(f"/student/courses/{self.c['id']}/weeks", name="E04 semanas y sesiones")
    @task(4)
    def notas(self): self.client.get("/student/history", name="E05 mis participaciones y notas")
    @task(2)
    def evaluaciones(self): self.client.get("/student/evaluations", name="E06 mis evaluaciones")
    @task(2)
    def ranking(self): self.client.get(f"/courses/{self.c['id']}/live-ranking", name="E07 ranking del curso")
    @task(1)
    def historial_quiz(self): self.client.get("/student/live-activity-history", name="E08 historial de quizzes")
    @task(2)
    def actividad(self):
        act = self.c["actividad"]
        with self.client.post("/student/quick-activities/join", json={"code": act["code"]}, name="E09 unirse con código/QR", catch_response=True) as r:
            if r.status_code != 200: r.failure(f"join {r.status_code}"); return
        with self.client.post(f"/student/quick-activities/{act['id']}/responses", name="E10 enviar respuestas (escritura)", catch_response=True,
                              json={"code": act["code"], "answers": [{"question_id": q, "selected_option": random.randrange(4)} for q in act["preguntas"]]}) as r:
            if r.status_code not in (201, 409): r.failure(f"submit {r.status_code}")
            else: r.success()
    @task(1)
    def revisiones(self): self.client.get("/student/review-requests", name="E11 mis solicitudes de revisión")

class Docente(HttpUser):
    weight = 1
    wait_time = between(3, 8)
    def on_start(self):
        with _lock: self.c = next(_docentes)
        self.client.post("/auth/login", json={"username": self.c["docente"], "password": pw(self.c["docente"])}, name="D01 inicio de sesión")
        self.base = f"/courses/{self.c['id']}"
    def on_stop(self): self.client.post("/auth/logout", name="D10 cierre de sesión")
    @task(3)
    def lista(self): self.client.get(f"{self.base}/students", name="D02 lista de estudiantes")
    @task(2)
    def notas(self): self.client.get(f"{self.base}/participations", name="D03 participaciones y notas")
    @task(2)
    def matriz(self): self.client.get(f"{self.base}/weekly-grades?cycle_id={D['cycle']}", name="D04 matriz semanal de notas")
    @task(1)
    def equidad(self): self.client.get(f"{self.base}/fairness-metrics", name="D05 métricas de equidad")
    @task(1)
    def actividades(self): self.client.get(f"{self.base}/quick-activities", name="D06 actividades rápidas")
    @task(2)
    def asistencia(self):
        al = random.choice(self.c["alumnos"])
        self.client.put(f"/class-sessions/{self.c['sesion']}/attendance", json={"attendance": [{"student_id": al["id"], "present": random.random() > 0.2}]}, name="D07 registrar asistencia (escritura)")
    @task(2)
    def seleccion(self):
        with self.client.post(f"{self.base}/sessions/select", json={"class_session_id": self.c["sesion"], "k": 2, "method": "bayesian_fairness"}, name="D08 selección de estudiantes (escritura)", catch_response=True) as r:
            if r.status_code != 201: r.failure(f"select {r.status_code}"); return
            run = r.json()
        self.client.post(f"{self.base}/decision-runs/{run['decision_run_id']}/participations", name="D09 registrar notas (escritura)",
                         json={"participations": [{"student_id": i, "score": round(random.uniform(1, 5), 1), "present": True, "grade_visible": True} for i in run["selected_student_ids"]]})
