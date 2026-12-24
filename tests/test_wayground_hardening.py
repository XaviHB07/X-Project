"""Wayground sobre la versión optimizada: límites de subida y defensas del archivo.

Estas pruebas verifican que la funcionalidad de Wayground respeta los controles
de la versión de seguridad y rendimiento: el límite de tamaño por ruta del
middleware, la defensa contra .xlsx que se expanden en exceso y la ejecución de
las cargas fuera del bucle de eventos.
"""
import inspect
import io
import json
import zipfile

from fastapi.testclient import TestClient

from src.api import main as api_main
from tests.test_sprint7_and_pending import (
    _enroll_and_login_student,
    _login_as_teacher,
    _teacher_course,
    client,  # noqa: F401
)
from tests.test_wayground_integration import _create_wayground


def _root(course_id: int, activity_id: int) -> str:
    return f"/courses/{course_id}/wayground-activities/{activity_id}"


def _big_csv(rows: int) -> bytes:
    lines = ["Name,Score"] + [f"SIN-CODIGO-{index:05d},{index % 900}" for index in range(rows)]
    return ("\n".join(lines) + "\n").encode("utf-8")


class TestWaygroundSobreVersionOptimizada:
    def test_reporte_mayor_a_64_kb_se_acepta_en_vista_previa(self, client: TestClient):
        """El límite general de 64 KB no debe aplicarse a los reportes de Wayground."""
        _, course = _teacher_course(client, code="WAYBIG", name="Wayground grande")
        activity = _create_wayground(client, course["id"])
        report = _big_csv(4000)
        assert len(report) > 64 * 1024
        response = client.post(
            f"{_root(course['id'], activity['id'])}/preview",
            files={"file": ("reporte.csv", report, "text/csv")},
        )
        assert response.status_code == 200, response.text
        assert len(response.json()["rows"]) == 4000

    def test_reporte_mayor_a_64_kb_se_acepta_al_cargar_resultados(self, client: TestClient):
        _, course = _teacher_course(client, code="WAYBIG2", name="Wayground grande 2")
        first = _enroll_and_login_student(client, course["id"], "G001", "Gran Alumno")
        second = _enroll_and_login_student(client, course["id"], "G002", "Gran Alumna")
        activity = _create_wayground(client, course["id"])
        padding = "x" * 40_000                                  # campo «Info» largo en cada fila
        report = (
            f"Name,Score,Info\nG001,500,{padding}\nG002,300,{padding}\n"
        ).encode("utf-8")
        assert len(report) > 64 * 1024
        _login_as_teacher(client)
        root = _root(course["id"], activity["id"])
        preview = client.post(f"{root}/preview", files={"file": ("r.csv", report, "text/csv")})
        assert preview.status_code == 200, preview.text
        by_name = {r["source_name"]: r["source_row"] for r in preview.json()["rows"]}
        imported = client.post(
            f"{root}/results",
            files={"file": ("r.csv", report, "text/csv")},
            data={"assignments": json.dumps([
                {"source_row": by_name["G001"], "student_id": first},
                {"source_row": by_name["G002"], "student_id": second},
            ])},
        )
        assert imported.status_code == 200, imported.text
        assert [row["student_code"] for row in imported.json()["results"]] == ["G001", "G002"]

    def test_archivo_sobre_el_limite_de_subida_se_rechaza_con_413(self, client: TestClient):
        _, course = _teacher_course(client, code="WAYMAX", name="Wayground máximo")
        activity = _create_wayground(client, course["id"])
        too_big = b"Name,Score\n" + b"A,1\n" * (4 * 1024 * 1024)   # ≈ 16 MB, por encima de 12 MB
        response = client.post(
            f"{_root(course['id'], activity['id'])}/preview",
            files={"file": ("enorme.csv", too_big, "text/csv")},
        )
        assert response.status_code == 413

    def test_xlsx_que_se_expande_en_exceso_se_rechaza(self, client: TestClient):
        _, course = _teacher_course(client, code="WAYZIP", name="Wayground zip")
        activity = _create_wayground(client, course["id"])
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("[Content_Types].xml", "<Types/>")
            archive.writestr("xl/workbook.xml", b"\0" * (60 * 1024 * 1024))   # 60 MB al descomprimir
        bomb = buffer.getvalue()
        assert len(bomb) < 1024 * 1024                                          # pesa menos de 1 MB
        response = client.post(
            f"{_root(course['id'], activity['id'])}/preview",
            files={"file": ("bomba.xlsx", bomb, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
        assert response.status_code == 422
        assert "descomprimido" in response.json()["detail"]

    def test_archivo_zip_corrupto_con_extension_xlsx_se_rechaza(self, client: TestClient):
        _, course = _teacher_course(client, code="WAYBAD", name="Wayground dañado")
        activity = _create_wayground(client, course["id"])
        response = client.post(
            f"{_root(course['id'], activity['id'])}/preview",
            files={"file": ("dañado.xlsx", b"esto no es un zip", "application/octet-stream")},
        )
        assert response.status_code == 422

    def test_las_cargas_se_atienden_en_el_pool_de_hilos(self):
        """Funciones normales (no `async`): FastAPI las ejecuta en el pool de hilos
        y el procesamiento del reporte no bloquea el servidor para los demás."""
        assert not inspect.iscoroutinefunction(api_main.preview_wayground_results)
        assert not inspect.iscoroutinefunction(api_main.import_wayground_results)
