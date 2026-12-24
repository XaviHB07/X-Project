"""Regresión de seguridad (PRU-01).

Cada prueba indica el control o hallazgo que protege. Cubre lo corregido y lo
que ya era correcto antes de la auditoría, para que ningún cambio lo rompa.
Datos ficticios; base SQLite temporal.
"""

import io
import json
import logging
import time
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

ADMIN, ADMIN_PW = "admin.seguridad", "Clave-Ficticia-Seguridad-01"


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/s.db")
    monkeypatch.setenv("ADMIN_USERNAME", ADMIN)
    monkeypatch.setenv("ADMIN_PASSWORD", ADMIN_PW)
    monkeypatch.setenv("TEACHER_INITIAL_PASSWORD", "random")
    monkeypatch.delenv("STUDENT_INITIAL_PASSWORD", raising=False)   # valor por defecto: el código
    monkeypatch.setenv("SESSION_MAX_PER_USER", "5")
    from src.api.main import app

    with TestClient(app, raise_server_exceptions=False) as admin:
        assert login(admin, ADMIN, ADMIN_PW).status_code == 200
        yield Env(app, admin)


def login(client, user, password, **kw):
    return client.post("/auth/login", json={"username": user, "password": password}, **kw)


class Env:
    """Dos cursos de docentes distintos, con dos estudiantes cada uno."""

    def __init__(self, app, admin):
        self.app, self.admin = app, admin
        self.ctx = app.state.app_context
        self.engine = self.ctx.auth_service._session_factory.engine
        self.cycle = admin.post("/cycles", json={"name": "SEG", "starts_on": "2026-12-14"}).json()["id"]
        self.a, self.b = self._course("A", "46000001"), self._course("B", "46000002")

    def client(self):
        return TestClient(self.app, raise_server_exceptions=False)

    def activate(self, user, temporary, password=None):
        c = self.client()
        assert login(c, user, temporary).status_code == 200
        password = password or f"Definitiva-Ficticia-{user[::-1]}"
        assert c.post("/auth/change-password", json={"new_password": password}).status_code == 200
        c.password = password
        return c

    def _course(self, name, dni):
        course = self.admin.post("/courses", json={"name": f"Curso {name}", "cycle_id": self.cycle}).json()["id"]
        t = self.admin.post("/admin/teachers", json={
            "dni": dni, "last_names": "Doc", "first_names": name, "email": f"doc{name.lower()}@ficticio.example",
            "course_ids": [course]}).json()
        teacher = self.activate(dni, t["temporary_password"])
        students = [teacher.post(f"/courses/{course}/students", json={
            "external_ref": f"SEG{name}{i}", "display_name": f"Est {name}{i}",
            "email": f"seg{name.lower()}{i}@ficticio.example"}).json() for i in (1, 2)]
        return dict(course=course, teacher=teacher, teacher_id=t["id"], dni=dni, students=students,
                    temp=t["temporary_password"])

    def graded(self, side, score=3.0, visible=True):
        d = getattr(self, side)
        t, c = d["teacher"], d["course"]
        session = t.post(f"/courses/{c}/class-sessions", json={"topic": "T"}).json()
        run = t.post(f"/courses/{c}/sessions/select", json={"class_session_id": session["id"], "k": 2, "method": "roulette"}).json()
        url = f"/courses/{c}/decision-runs/{run['decision_run_id']}/participations"
        rows = t.post(url, json={"participations": [
            {"student_id": i, "score": score, "present": True, "grade_visible": visible, "comment": "RESERVADO"}
            for i in run["selected_student_ids"]]}).json()
        return session, run, url, rows


def docx(text_="Contenido ficticio"):
    from docx import Document
    b = io.BytesIO(); d = Document(); d.add_paragraph(text_); d.save(b)
    return b.getvalue()


class Records(logging.Handler):
    def __init__(self):
        super().__init__(); self.rows = []

    def emit(self, record):
        self.rows.append(json.loads(record.getMessage()))


@pytest.fixture()
def audit_rows():
    logger, handler = logging.getLogger("lobo.auditoria"), Records()
    logger.addHandler(handler); old = logger.level; logger.setLevel(logging.INFO)
    yield handler.rows
    logger.removeHandler(handler); logger.setLevel(old)


# --------------------------------------------------------------- contraseñas
class TestContrasenas:
    def test_clave_inicial_del_docente_es_aleatoria(self, env):
        """H-003 (docentes)"""
        assert env.a["temp"] != env.a["dni"] and len(env.a["temp"]) == 11
        t = env.admin.post("/admin/teachers", json={"dni": "46000009", "last_names": "X", "first_names": "Y",
                                                    "email": "doc9@ficticio.example", "course_ids": []}).json()
        assert login(env.client(), "46000009", "46000009").status_code == 401
        c = env.client(); assert login(c, "46000009", t["temporary_password"]).status_code == 200
        assert c.get("/courses").status_code == 403                    # cambio obligatorio
        assert c.post("/auth/change-password", json={"new_password": t["temporary_password"]}).status_code == 422

    def test_clave_inicial_del_estudiante_es_su_codigo(self, env):
        """Comportamiento original, conservado por decisión del responsable
        del equipo. Se mantiene el cambio obligatorio en el primer ingreso."""
        assert env.a["students"][0]["temporary_password"] == "SEGA1"
        c = env.client(); r = login(c, "SEGA1", "SEGA1")
        assert r.status_code == 200 and r.json()["must_change_password"] is True
        assert c.get("/student/courses").status_code == 403
        assert c.post("/auth/change-password", json={"new_password": "SEGA1SEGA1SEGA1"}).status_code == 422

    def test_politica_aleatoria_para_estudiantes(self, env, monkeypatch):
        """Disponible por configuración si se decide cerrar H-003 del todo."""
        monkeypatch.setenv("STUDENT_INITIAL_PASSWORD", "random")
        st = env.a["teacher"].post(f"/courses/{env.a['course']}/students", json={"external_ref": "SEGA9", "display_name": "E"}).json()
        assert st["temporary_password"] != "SEGA9"
        assert login(env.client(), "SEGA9", "SEGA9").status_code == 401

    def test_clave_temporal_vence(self, env):
        """H-003: la de un docente nuevo y la de cualquier restablecimiento."""
        st = env.a["students"][0]["id"]
        temp = env.a["teacher"].post(f"/students/{st}/reset-password").json()["temporary_password"]
        with env.engine.begin() as cx:
            cx.execute(text("UPDATE users SET temp_password_expires_at='2020-01-01 00:00:00' WHERE username='SEGA1'"))
        r = login(env.client(), "SEGA1", temp)
        assert r.status_code == 401 and "venció" in r.json()["detail"]

    def test_hash_argon2id_y_migracion_desde_pbkdf2(self, env):
        """REN-07: las cuentas anteriores entran y se actualizan solas."""
        import base64, hashlib
        salt = b"0123456789abcdef"; pw = env.a["teacher"].password
        old = "pbkdf2_sha256$310000$%s$%s" % (base64.b64encode(salt).decode(), base64.b64encode(
            hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 310000)).decode())
        q = text("SELECT password_hash FROM users WHERE username='46000001'")
        with env.engine.begin() as cx:
            assert cx.execute(q).scalar().startswith("$argon2id$v=19$m=19456,t=2,p=1$")
            cx.execute(text("UPDATE users SET password_hash=:h WHERE username='46000001'"), {"h": old})
        assert login(env.client(), "46000001", "otra-clave-0001").status_code == 401
        assert login(env.client(), "46000001", pw).status_code == 200
        with env.engine.begin() as cx:
            assert cx.execute(q).scalar().startswith("$argon2id$")
        assert login(env.client(), "46000001", pw).status_code == 200

    def test_cambio_exige_la_actual_y_rechaza_derivadas(self, env):
        """H-008"""
        t = env.a["teacher"]; new = "Otra-Clave-Ficticia-77"
        assert t.post("/auth/change-password", json={"new_password": new}).status_code == 403
        assert t.post("/auth/change-password", json={"new_password": new, "current_password": "mala"}).status_code == 403
        assert t.post("/auth/change-password", json={"new_password": "x46000001xxxx", "current_password": t.password}).status_code == 422
        assert t.post("/auth/change-password", json={"new_password": t.password, "current_password": t.password}).status_code == 422
        assert t.post("/auth/change-password", json={"new_password": new, "current_password": t.password}).status_code == 200


# --------------------------------------------------------------- intentos
class TestIntentos:
    def test_fuerza_bruta_se_frena_y_no_revela_cuentas(self, env):
        """H-004"""
        for user in ("46000001", "no.existe"):
            codes = [login(env.client(), user, f"mala-clave-{i:04d}").status_code for i in range(7)]
            assert codes == [401] * 5 + [429] * 2
        r = login(env.client(), "46000001", env.a["teacher"].password)
        assert r.status_code == 429 and int(r.headers["retry-after"]) <= 60

    def test_un_tercero_no_puede_bloquear_al_titular(self, env):
        """H-004: el navegador del titular (dispositivo conocido) sigue entrando."""
        for i in range(30):
            login(env.client(), "46000001", f"mala-clave-{i:04d}")
        t = env.a["teacher"]
        assert login(t, "46000001", t.password).status_code == 200

    def test_clase_completa_desde_la_misma_direccion(self, env):
        """H-004: 50 ingresos correctos y algunos errores no bloquean a nadie."""
        t, c = env.a["teacher"], env.a["course"]
        for i in range(50):
            st = t.post(f"/courses/{c}/students", json={"external_ref": f"AULA{i:02d}", "display_name": f"E{i}"}).json()
            browser = env.client()
            if i % 5 == 0:
                assert login(browser, f"AULA{i:02d}", "me-equivoque-01").status_code == 401
            assert login(browser, f"AULA{i:02d}", st["temporary_password"]).status_code == 200

    def test_rociado_desde_una_direccion(self, env, monkeypatch):
        """H-004: una clave contra muchas cuentas."""
        monkeypatch.setenv("LOGIN_IP_MAX_FAILURES", "20")
        codes = [login(env.client(), f"usuario{i}", "Clave-Comun-2026").status_code for i in range(25)]
        assert codes[:20] == [401] * 20 and set(codes[20:]) == {429}

    def test_direccion_del_cliente_no_se_falsifica(self, env, monkeypatch):
        """H-004: X-Forwarded-For escrito por el cliente no evita el límite."""
        monkeypatch.setenv("TRUSTED_PROXY_HOPS", "1")
        codes = [login(env.client(), "46000001", "mala-clave-0001",
                       headers={"X-Forwarded-For": f"10.0.0.{i}, 203.0.113.9"}).status_code for i in range(7)]
        assert codes[-1] == 429

    def test_direccion_detras_de_cloudflare(self, env, monkeypatch, audit_rows):
        """Compatibilidad con Cloudflare: se usa la cabecera del proxy."""
        monkeypatch.setenv("CLIENT_IP_HEADER", "CF-Connecting-IP")
        login(env.client(), "x", "y", headers={"CF-Connecting-IP": "198.51.100.7", "X-Forwarded-For": "1.2.3.4"})
        assert audit_rows[-1]["ip"] == "198.51.100.7"

    def test_codigos_de_actividad_y_revisiones(self, env):
        """H-028"""
        s = env.activate("SEGA1", env.a["students"][0]["temporary_password"])
        codes = [s.post("/student/quick-activities/join", json={"code": f"ZZZ{i:03d}"}).status_code for i in range(12)]
        assert codes == [404] * 10 + [429] * 2
        rows = env.graded("a")[3]
        mine = next(r["id"] for r in rows if r["student_id"] == env.a["students"][0]["id"])
        body = {"participation_id": mine, "reason": "x"}
        assert [s.post("/student/review-requests", json=body).status_code for _ in range(3)] == [201, 409, 409]


# --------------------------------------------------------------- sesiones
class TestSesiones:
    def test_cookie(self, env, monkeypatch):
        """H-006"""
        monkeypatch.setenv("APP_ENV", "production"); monkeypatch.setenv("PUBLIC_BASE_URL", "https://lobo.ficticio.example")
        for cookie in login(env.client(), ADMIN, ADMIN_PW).headers.get_list("set-cookie"):
            low = cookie.lower()
            assert "secure" in low and "httponly" in low and "samesite=strict" in low
        assert env.client().get("/").headers["strict-transport-security"].startswith("max-age=31536000")

    def test_inactividad_y_depuracion(self, env, monkeypatch):
        """H-019"""
        monkeypatch.setenv("AUTH_CACHE_SECONDS", "0")
        t = env.a["teacher"]; assert t.get("/auth/me").status_code == 200
        old = (datetime.now(timezone.utc) - timedelta(minutes=61)).strftime("%Y-%m-%d %H:%M:%S")
        with env.engine.begin() as cx:
            cx.execute(text("UPDATE auth_sessions SET last_seen_at=:t"), {"t": old})
        assert t.get("/auth/me").status_code == 401

    def test_sesiones_vencidas_se_borran(self, env):
        """H-019: también las de cuentas que no vuelven a ingresar."""
        with env.engine.begin() as cx:
            cx.execute(text("INSERT INTO auth_sessions (token_hash,user_id,expires_at,created_at) VALUES ('viejo',2,'2020-01-01','2020-01-01')"))
        login(env.client(), ADMIN, ADMIN_PW)
        with env.engine.begin() as cx:
            assert cx.execute(text("SELECT COUNT(*) FROM auth_sessions WHERE token_hash='viejo'")).scalar() == 0

    def test_tope_de_sesiones(self, env):
        """H-019"""
        cs = []
        for _ in range(7):
            c = env.client(); login(c, ADMIN, ADMIN_PW); cs.append(c)
        assert [c.get("/auth/me").status_code for c in cs] == [401, 401] + [200] * 5

    def test_cierre_baja_y_restablecimiento_son_inmediatos(self, env):
        """La caché de sesión no retrasa la pérdida de acceso."""
        c = env.client(); login(c, ADMIN, ADMIN_PW); c.get("/auth/me")
        token = c.cookies["aula_session"]; c.post("/auth/logout")
        again = env.client(); again.cookies.set("aula_session", token)
        assert again.get("/auth/me").status_code == 401
        t = env.a["teacher"]; assert t.get("/courses").status_code == 200
        env.admin.patch(f"/admin/teachers/{env.a['teacher_id']}/status", json={"active": False})
        assert t.get("/courses").status_code == 401
        t = env.b["teacher"]; assert t.get("/courses").status_code == 200
        env.admin.post(f"/admin/teachers/{env.b['teacher_id']}/reset-password")
        assert t.get("/courses").status_code == 401


    def test_revocacion_durante_una_lectura_no_se_guarda(self, env, monkeypatch):
        """La sesión leída antes de una revocación no queda en la caché."""
        auth = env.ctx.auth_service; t = env.a["teacher"]; token = t.cookies["aula_session"]
        auth.invalidate_user(env.a["teacher_id"])
        build, fired = auth._session_factory, []

        def interleaved():
            session = build(); close = session.close
            if not fired:
                fired.append(1)

                def closing():            # la revocación llega al terminar la lectura
                    close(); auth.set_teacher_active(env.a["teacher_id"], False)
                session.close = closing
            return session
        monkeypatch.setattr(auth, "_session_factory", interleaved)
        auth.user_for_token(token)
        assert fired and auth.cached_user(token) is None and auth.user_for_token(token) is None

    @pytest.mark.parametrize("change", ["reset", "baja"])
    def test_ingreso_simultaneo_con_un_restablecimiento(self, env, monkeypatch, change):
        """La clave anterior no abre sesión si cambió mientras se comprobaba."""
        from src.services import auth_service as module
        auth, tid, real, fired = env.ctx.auth_service, env.a["teacher_id"], module.verify_password, []

        def slow(password, encoded):
            ok = real(password, encoded)
            if not fired:
                fired.append(1)
                auth.reset_teacher_password(tid) if change == "reset" else auth.set_teacher_active(tid, False)
            return ok
        monkeypatch.setattr(module, "verify_password", slow)
        assert auth.login(env.a["dni"], env.a["teacher"].password) is None
        with env.engine.begin() as cx:
            assert cx.execute(text("SELECT COUNT(*) FROM auth_sessions WHERE user_id=:u"), {"u": tid}).scalar() == 0

    def test_cambio_de_clave_no_pisa_un_restablecimiento(self, env, monkeypatch):
        from src.services import auth_service as module
        auth, tid, real = env.ctx.auth_service, env.a["teacher_id"], module.hash_password
        temporary = []

        def slow(password):
            temporary.append(auth.reset_teacher_password(tid)); return real(password)
        monkeypatch.setattr(module, "hash_password", slow)
        with pytest.raises(module.WrongCurrentPasswordError):
            auth.change_password(tid, "Otra-Clave-Ficticia-99", None, env.a["teacher"].password)
        assert auth.login(env.a["dni"], temporary[0]) is not None

    def _quiz(self, env):
        t, c = env.a["teacher"], env.a["course"]
        q = t.post(f"/courses/{c}/quick-activities", json={"title": "Q", "mode": "live", "question_seconds": 60,
            "questions": [{"prompt": "P", "options": ["A", "B"], "correct_option": 1}]}).json()
        q = t.post(f"/courses/{c}/quick-activities/{q['id']}/publish", json={"duration_minutes": 60}).json()
        s = env.activate("SEGA1", "SEGA1")
        assert s.post("/student/quick-activities/join", json={"code": q["join_code"]}).status_code == 200
        question = t.post(f"/courses/{c}/quick-activities/{q['id']}/live/advance").json()["question"]["id"]
        url = f"/student/quick-activities/{q['id']}/live"
        assert s.get(url).status_code == 200
        return s, url, question

    def test_retiro_del_curso_corta_el_cuestionario_en_curso(self, env):
        s, url, question = self._quiz(env); sid = env.a["students"][0]["id"]; answer = {"question_id": question, "selected_option": 1}
        assert env.a["teacher"].patch(f"/students/{sid}", json={"active": False}).status_code == 200
        assert s.get(url).status_code == 403 and s.post(url + "/answers", json=answer).status_code == 403
        assert env.a["teacher"].patch(f"/students/{sid}", json={"active": True}).status_code == 200
        assert s.get(url).status_code == 200 and s.post(url + "/answers", json=answer).status_code == 201

    def test_memoria_del_cuestionario_se_libera(self, env):
        self._quiz(env); quick = env.ctx.quick_activity_service
        assert quick._mem
        quick._mem = {k: (v[0] - 200, v[1]) for k, v in quick._mem.items()}; quick._swept -= 61
        quick._sweep()
        assert not quick._mem and not quick._locks

# --------------------------------------------------------------- autorización
class TestAutorizacion:
    def test_docente_no_toma_cuentas_de_otro_curso(self, env):
        """H-005, dos variantes."""
        st = env.b["students"][0]
        env.activate("SEGB1", st["temporary_password"])
        t, c = env.a["teacher"], env.a["course"]
        mine = t.post(f"/courses/{c}/students", json={"external_ref": "SEGB1", "display_name": "x"}).json()
        assert t.post(f"/students/{mine['id']}/reset-password").status_code == 403
        t.post(f"/courses/{c}/students", json={"external_ref": "CAMBIADO", "display_name": "x", "email": "segb2@ficticio.example"})
        with env.engine.begin() as cx:
            names = set(cx.execute(text("SELECT username FROM users")).scalars())
        assert "SEGB2" in names and "CAMBIADO" not in names
        assert t.post(f"/students/{env.a['students'][0]['id']}/reset-password").status_code == 200
        assert env.admin.post(f"/students/{mine['id']}/reset-password").status_code == 200

    def test_no_se_selecciona_ni_califica_a_estudiantes_de_otro_curso(self, env):
        """H-030"""
        own, other = env.a["students"][0]["id"], env.b["students"][0]["id"]
        for ids in ([other], [own, other]):
            r = env.a["teacher"].post(f"/courses/{env.a['course']}/sessions/select",
                                      json={"present_student_ids": ids, "k": 1, "method": "bayesian_fairness"})
            assert r.status_code in (400, 404)
        with env.engine.begin() as cx:
            assert cx.execute(text("SELECT COUNT(*) FROM selection_events")).scalar() == 0

    def test_asignacion_masiva(self, env):
        s = env.activate("SEGA1", env.a["students"][0]["temporary_password"])
        mine = next(r for r in env.graded("a", 2.0)[3] if r["student_id"] == env.a["students"][0]["id"])
        r = s.post("/student/review-requests", json={"participation_id": mine["id"], "reason": "x", "status": "resolved",
                                                     "revised_score": 5, "course_id": env.b["course"], "student_user_id": 1}).json()
        assert r["status"] == "pending" and r["course_id"] == env.a["course"]
        assert s.get("/student/history").json()[0]["score"] == 2.0

    def test_nota_oculta(self, env):
        s = env.activate("SEGA1", env.a["students"][0]["temporary_password"])
        env.graded("a", 4.5, visible=False)
        body = s.get("/student/history").text
        assert "4.5" not in body and "RESERVADO" not in body

    def test_anonimo_solo_accede_a_rutas_publicas(self, env):
        an, abiertas = env.client(), set()
        import re
        for path, ops in env.app.openapi()["paths"].items():
            for method in ops:
                if an.request(method.upper(), re.sub(r"\{[^}]+\}", "1", path), json={}).status_code != 401:
                    abiertas.add(path)
        assert abiertas == {"/health", "/ready", "/auth/login", "/auth/logout"}


# --------------------------------------------------------------- integridad
class TestIntegridad:
    def test_historial_de_notas(self, env):
        """H-010: valor anterior, nuevo, autor y las demás vías de cambio."""
        _, run, url, rows = env.graded("a", 2.0)
        t, c = env.a["teacher"], env.a["course"]
        t.post(url, json={"participations": [{"student_id": r["student_id"], "score": 4.0, "present": True} for r in rows]})
        h = [x for x in t.get(f"/courses/{c}/grade-audit").json() if x["field"] == "score" and x["action"] == "cambio"]
        assert len(h) == 2 and {(x["old_value"], x["new_value"]) for x in h} == {("2.0", "4.0")}
        assert {x["actor_user_id"] for x in h} == {env.a["teacher_id"]}
        assert env.b["teacher"].get(f"/courses/{c}/grade-audit").status_code == 403

    def test_revision_deja_historial(self, env):
        s = env.activate("SEGA1", env.a["students"][0]["temporary_password"])
        mine = next(r for r in env.graded("a", 2.0)[3] if r["student_id"] == env.a["students"][0]["id"])
        rq = s.post("/student/review-requests", json={"participation_id": mine["id"], "reason": "x"}).json()
        t, c = env.a["teacher"], env.a["course"]
        assert t.patch(f"/courses/{c}/review-requests/{rq['id']}", json={
            "status": "resolved", "resolution_comment": "ok", "revised_score": 5}).status_code == 200
        h = t.get(f"/courses/{c}/grade-audit").json()
        assert any(x["old_value"] == "2.0" and float(x["new_value"] or 0) == 5 for x in h)

    def test_seleccion_idempotente(self, env):
        """H-033"""
        t, c = env.a["teacher"], env.a["course"]
        ses = t.post(f"/courses/{c}/class-sessions", json={"topic": "T"}).json()["id"]
        body = {"class_session_id": ses, "k": 1, "method": "roulette", "request_id": "clic-1"}
        r = [t.post(f"/courses/{c}/sessions/select", json=body).json() for _ in range(3)]
        assert len({x["decision_run_id"] for x in r}) == 1 and r[0]["selected_student_ids"] == r[2]["selected_student_ids"]

    def test_cuota_de_materiales(self, env, monkeypatch):
        """H-018"""
        from src import settings
        data = docx(); monkeypatch.setattr(settings, "materials_quota_bytes", lambda: int(len(data) * 1.5))
        url = f"/courses/{env.a['course']}/materials"
        codes = [env.a["teacher"].post(url, files={"file": (f"{i}.docx", data, "x")}).status_code for i in range(2)]
        assert codes == [201, 413]


# --------------------------------------------------------------- HTTP y entradas
class TestHttp:
    def test_cabeceras_en_toda_respuesta(self, env, monkeypatch):
        """H-007, H-031: también en errores y rechazos."""
        monkeypatch.setattr(env.ctx.fairness_service, "compute_for_course", lambda *_: 1 / 0)
        t, c = env.a["teacher"], env.a["course"]
        rs = [t.get("/"), t.get("/assets/app.js"), t.get(f"/courses/{c}/students"), env.client().get("/courses"),
              t.get("/no/existe"), t.get(f"/courses/{c}/fairness-metrics")]
        assert rs[-1].status_code == 500 and "ZeroDivision" not in rs[-1].text and "Referencia" in rs[-1].text
        for r in rs:
            assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
            assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
            assert "cache-control" in r.headers
        for r in rs[2:]:
            assert r.headers["cache-control"] == "no-store"

    def test_origen_ajeno(self, env):
        """H-022"""
        for h in ({"Origin": "https://otro.example"}, {"Origin": "null"}, {"Sec-Fetch-Site": "cross-site"}):
            assert env.admin.post("/cycles", json={"name": "X"}, headers=h).status_code == 403
        assert env.admin.post("/cycles", json={"name": "X"}, headers={"Origin": "http://testserver"}).status_code == 201

    def test_tamano_de_peticion(self, env):
        """H-032"""
        assert login(env.client(), "x", "A" * 70_000).status_code == 413

    def test_peticion_sin_longitud_declarada(self, env):
        """Un proxy puede reenviar en partes: se acepta, con el mismo tamaño máximo."""
        h = {"Content-Type": "application/json"}
        assert env.client().post("/auth/login", content=iter([b'{"username":"x",', b'"password":"y"}']), headers=h).status_code == 401
        r = env.client().post("/auth/login", content=iter([b"A" * 40_000] * 2), headers=h)
        assert (r.status_code, r.json()["detail"]) == (413, "La petición supera el tamaño máximo permitido.")

    def test_entradas_fuera_de_rango(self, env):
        """H-020"""
        t, c, i = env.a["teacher"], env.a["course"], env.a["students"][0]["id"]
        assert env.admin.get("/courses/99999999999999999999").status_code == 422
        assert t.get(f"/students/{i}/history", params={"limit": -5}).status_code == 422
        assert env.admin.patch(f"/cycles/{env.cycle}", json={"specialty_id": 987654}).status_code == 404
        r = t.post(f"/courses/{c}/sessions/select", json={"present_student_ids": [i], "k": 1, "method": "weighted_softmax", "method_params": {"tau": 0}})
        assert r.status_code == 400

    def test_inyeccion_sql_y_rutas(self, env):
        assert login(env.client(), "' OR '1'='1", "' OR '1'='1").status_code == 401
        for p in ("/assets/", "/assets/vendor/", "/assets/..%2f..%2fmain.py", "/assets/%2e%2e/%2e%2e/main.py"):
            assert env.client().get(p).status_code == 404

    def test_archivos(self, env):
        url, t = f"/courses/{env.a['course']}/materials", env.a["teacher"]
        for name, data in (("a.exe", b"MZ"), ("a.html", b"<script>"), ("a.pdf", b"no"), ("a.docx", b"no"), ("a.docx.html", docx())):
            assert t.post(url, files={"file": (name, data, "x")}).status_code == 400
        m = t.post(url, files={"file": ("../../x.docx", docx(), "x")}).json()
        d = t.get(f"{url}/{m['id']}/content")
        assert m["file_name"] == "x.docx" and d.headers["content-disposition"].startswith("attachment")

    def test_bomba_de_descompresion(self, env):
        import zipfile
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("word/document.xml", b"0" * (60 * 1024 * 1024))
        start = time.monotonic()
        r = env.a["teacher"].post(f"/courses/{env.a['course']}/materials", files={"file": ("b.docx", b.getvalue(), "x")})
        assert r.status_code == 400 and time.monotonic() - start < 5


# --------------------------------------------------------------- registro y arranque
class TestOperacion:
    def test_eventos_sin_secretos(self, env, audit_rows):
        """H-009"""
        login(env.client(), "46000001\nfalso", "Secreto-Que-No-Debe-Salir")
        login(env.client(), "46000001", env.a["teacher"].password)
        env.a["teacher"].get(f"/courses/{env.b['course']}/students")
        temp = env.admin.post(f"/admin/teachers/{env.b['teacher_id']}/reset-password").json()["temporary_password"]
        events = {r["evento"] for r in audit_rows}
        assert {"login_fallido", "login_correcto", "acceso_denegado", "restablecimiento_clave"} <= events
        dump = json.dumps(audit_rows)
        assert temp not in dump and "Secreto-Que" not in dump and env.a["teacher"].password not in dump

    def test_produccion_exige_dominio(self, monkeypatch):
        """H-024"""
        from src import settings
        monkeypatch.setenv("APP_ENV", "production"); monkeypatch.delenv("PUBLIC_BASE_URL", raising=False)
        with pytest.raises(RuntimeError):
            settings.validate_startup()

    def test_ready(self, env, monkeypatch):
        """H-027"""
        assert env.client().get("/ready").status_code == 200
        monkeypatch.setattr(env.engine, "connect", lambda *_: (_ for _ in ()).throw(OSError("caída")))
        r = env.client().get("/ready")
        assert r.status_code == 503 and "caída" not in r.text

    def test_segundo_administrador(self, env):
        """H-029"""
        from scripts.create_admin import set_admin
        factory = env.ctx.auth_service._session_factory
        assert set_admin(factory, "admin.dos", "Clave-Ficticia-Segundo-1") == "creada"
        c = env.client(); assert login(c, "admin.dos", "Clave-Ficticia-Segundo-1").json()["role"] == "administrador"
        assert set_admin(factory, ADMIN, "Clave-Ficticia-Recuperada-1") == "restablecida"
        assert env.admin.get("/auth/me").status_code in (200, 401)
        assert login(env.client(), ADMIN, "Clave-Ficticia-Recuperada-1").status_code == 200
        with pytest.raises(SystemExit):
            set_admin(factory, "46000001", "Clave-Ficticia-Tercera-1")
