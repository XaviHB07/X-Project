import io
import json
from datetime import time

from sqlalchemy import create_engine, inspect, text
from openpyxl import Workbook
from fastapi.testclient import TestClient

from src.services.bootstrap import _ensure_columns
from tests.test_sprint7_and_pending import (
    _enroll_and_login_student,
    _login_student,
    _login_as_teacher,
    _teacher_course,
    client,  # noqa: F401
)


def _create_wayground(client: TestClient, course_id: int, **overrides) -> dict:
    _login_as_teacher(client)
    payload = {
        "title": "Cacería Wayground",
        "external_url": "https://wayground.com/join?gc=123456",
        "activity_date": "2026-09-10",
        **overrides,
    }
    response = client.post(f"/courses/{course_id}/wayground-activities", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def _csv_report(rows: str) -> bytes:
    return (
        "Name,Score,Points,Total Points,Accuracy,Correct,Incorrect,Unattempted,Time Taken\n"
        f"{rows}"
    ).encode("utf-8")


class TestWaygroundImport:
    def test_csv_review_import_and_cumulative_ranking(self, client: TestClient):
        _, course = _teacher_course(client, code="WAY", name="Wayground")
        student_a = _enroll_and_login_student(client, course["id"], "A001", "Ana A")
        _enroll_and_login_student(client, course["id"], "B002", "Beto B")
        activity = _create_wayground(client, course["id"])
        report = _csv_report(
            "A001,1200,9,10,90%,9,1,0,2m 10s\n"
            "NOCODE,750,7,10,75%,7,3,0,3m 00s\n"
        )
        root = f"/courses/{course['id']}/wayground-activities/{activity['id']}"
        preview = client.post(
            f"{root}/preview",
            files={"file": ("wayground.csv", report, "text/csv")},
        )
        assert preview.status_code == 200, preview.text
        data = preview.json()
        assert data["point_field"] == "Score"
        assert data["rows"][0]["suggested_student_id"] == student_a
        assert data["rows"][0]["accuracy"] == "90%"
        assert data["rows"][0]["reported_points"] == "9"
        assert data["rows"][0]["total_points"] == "10"
        assert data["rows"][1]["suggested_student_id"] is None
        assert client.get(f"/courses/{course['id']}/live-ranking").json()["periods"][2][
            "students"
        ][0]["points"] == 0

        _login_as_teacher(client)
        student_b = next(
            row["student_id"]
            for row in data["students"]
            if row["student_code"] == "B002"
        )
        assignments = [
            {"source_row": data["rows"][0]["source_row"], "student_id": student_a},
            {"source_row": data["rows"][1]["source_row"], "student_id": student_b},
        ]
        imported = client.post(
            f"{root}/results",
            files={"file": ("wayground.csv", report, "text/csv")},
            data={"assignments": json.dumps(assignments)},
        )
        assert imported.status_code == 200, imported.text
        assert imported.json()["activity"]["is_imported"] is True
        assert [row["points"] for row in imported.json()["results"]] == [1200, 750]
        assert imported.json()["results"][0]["student_code"] == "A001"
        assert imported.json()["results"][0]["correct"] == "9"
        assert imported.json()["results"][0]["reported_points"] == "9"
        assert client.post(
            f"{root}/results",
            files={"file": ("wayground.csv", report, "text/csv")},
            data={"assignments": json.dumps(assignments)},
        ).status_code == 409

        ranking_response = client.get(f"/courses/{course['id']}/live-ranking")
        assert ranking_response.status_code == 200
        periods = {item["code"]: item for item in ranking_response.json()["periods"]}
        assert periods["apertura"]["quiz_count"] == 1
        assert periods["apertura"]["students"][0]["student_id"] == student_a
        assert periods["apertura"]["students"][0]["points"] == 1200
        assert periods["total"]["quiz_count"] == 1

        closing_activity = _create_wayground(
            client,
            course["id"],
            title="Cacería Wayground Clausura",
            activity_date="2026-11-20",
        )
        closing_report = _csv_report("A001,400,4,8,50%,4,4,0,1m\n")
        closing_root = (
            f"/courses/{course['id']}/wayground-activities/{closing_activity['id']}"
        )
        closing_preview = client.post(
            f"{closing_root}/preview",
            files={"file": ("closing.csv", closing_report, "text/csv")},
        ).json()
        closing_import = client.post(
            f"{closing_root}/results",
            files={"file": ("closing.csv", closing_report, "text/csv")},
            data={
                "assignments": json.dumps([{
                    "source_row": closing_preview["rows"][0]["source_row"],
                    "student_id": student_a,
                }])
            },
        )
        assert closing_import.status_code == 200, closing_import.text
        closing_ranking = client.get(f"/courses/{course['id']}/live-ranking").json()
        closing_periods = {item["code"]: item for item in closing_ranking["periods"]}
        assert closing_periods["clausura"]["quiz_count"] == 1
        assert closing_periods["clausura"]["students"][0]["student_id"] == student_a
        assert closing_periods["clausura"]["students"][0]["points"] == 400
        assert closing_periods["total"]["students"][0]["points"] == 1600
        _login_student(client, "A001")
        history = client.get("/student/live-activity-history")
        assert history.status_code == 200, history.text
        wayground_history = [
            item for item in history.json() if item["source"] == "wayground"
        ]
        assert [item["points"] for item in wayground_history] == [1200, 400]
        assert wayground_history[0]["activity_date"] == "2026-09-10"
        _login_as_teacher(client)
        assert client.get(
            f"/courses/{course['id']}/wayground-activities/{activity['id']}/results"
        ).json()["results"][1]["points"] == 750

    def test_xlsx_score_fallback_and_zero_padded_student_code(self, client: TestClient):
        _, course = _teacher_course(client, code="WAYXLSX", name="Wayground Excel")
        student_id = _enroll_and_login_student(
            client, course["id"], "000123", "Estudiante con código"
        )
        activity = _create_wayground(client, course["id"])
        workbook = Workbook()
        workbook.active.title = "Overview"
        workbook.active.append(["Summary"])
        participants = workbook.create_sheet("Participants")
        participants.append([
            "Name", "Score", "Accuracy", "Correct", "Incorrect", "Unattempted", "Time Taken"
        ])
        participants.append([123, 985, 0.9, 9, 1, 0, "1m 20s"])
        participants["A2"].number_format = "000000"
        file_data = io.BytesIO()
        workbook.save(file_data)

        response = client.post(
            f"/courses/{course['id']}/wayground-activities/{activity['id']}/preview",
            files={
                "file": (
                    "wayground-report.xlsx",
                    file_data.getvalue(),
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        assert response.status_code == 200, response.text
        preview = response.json()
        assert preview["sheet_name"] == "Participants"
        assert preview["point_field"] == "Score"
        assert preview["rows"][0]["source_name"] == "000123"
        assert preview["rows"][0]["points"] == 985
        assert preview["rows"][0]["suggested_student_id"] == student_id

    def test_actual_wayground_participant_data_export_preserves_metrics(self, client: TestClient):
        _, course = _teacher_course(client, code="WAYREAL", name="Wayground actual")
        student_id = _enroll_and_login_student(client, course["id"], "A001", "Ada Example")
        activity = _create_wayground(client, course["id"])
        workbook = Workbook()
        workbook.active.title = "Overview"
        workbook.active.append(["#", "Question", "Question Accuracy"])
        participants = workbook.create_sheet("Participant Data")
        participants.append([
            "Rank", "First Name", "Last Name", "Player Name", "Total Questions Attempted",
            "Accuracy", "Score", "Correct", "Yet to be graded", "Partially correct",
            "Incorrect", "Ungraded", "Unattempted", "Total Time Taken", "Started At",
            "Info", "Accommodations", "Points", "Total Points",
        ])
        participants.append([
            1, "Ada", "Example", "Ada Example", 5, "40%", 1970, 2, 0, 0, 3, 0, 0,
            time(0, 0, 15), "2026-12-20 07:22", None, "None", 2, 5,
        ])
        file_data = io.BytesIO()
        workbook.save(file_data)
        root = f"/courses/{course['id']}/wayground-activities/{activity['id']}"
        report = file_data.getvalue()

        preview = client.post(
            f"{root}/preview",
            files={"file": ("wayground-report.xlsx", report, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
        )
        assert preview.status_code == 200, preview.text
        data = preview.json()
        assert data["sheet_name"] == "Participant Data"
        assert data["point_field"] == "Score"
        row = data["rows"][0]
        assert row["source_name"] == "Ada Example"
        assert row["suggested_student_id"] is None
        assert row["match_status"] == "needs_review"
        assert row["points"] == 1970
        assert row["score"] == "1970"
        assert row["reported_points"] == "2"
        assert row["total_points"] == "5"
        assert row["questions_attempted"] == "5"
        assert row["correct"] == "2"
        assert row["incorrect"] == "3"
        assert row["time_taken"] == "00:00:15"
        assert row["first_name"] == "Ada"
        assert row["last_name"] == "Example"

        _login_as_teacher(client)
        imported = client.post(
            f"{root}/results",
            files={"file": ("wayground-report.xlsx", report, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            data={"assignments": json.dumps([{
                "source_row": row["source_row"],
                "student_id": student_id,
            }])},
        )
        assert imported.status_code == 200, imported.text
        result = imported.json()["results"][0]
        assert result["points"] == 1970
        assert result["score"] == "1970"
        assert result["reported_points"] == "2"
        assert result["total_points"] == "5"
        assert result["source_rank"] == "1"
        assert result["ungraded"] == "0"
        assert result["accommodations"] == "None"

        ranking = client.get(f"/courses/{course['id']}/live-ranking")
        assert ranking.status_code == 200
        total_period = next(
            period for period in ranking.json()["periods"] if period["code"] == "total"
        )
        assert total_period["students"][0]["points"] == 1970

    def test_unmatched_and_duplicate_assignments_block_save(self, client: TestClient):
        _, course = _teacher_course(client, code="WAYMAP", name="Wayground Match")
        student_id = _enroll_and_login_student(client, course["id"], "A001", "Ana A")
        _enroll_and_login_student(client, course["id"], "B002", "Beto B")
        activity = _create_wayground(client, course["id"])
        report = _csv_report(
            "UNKNOWN1,20,1,2,50%,1,1,0,1m\n"
            "UNKNOWN2,30,2,3,60%,2,1,0,1m\n"
        )
        root = f"/courses/{course['id']}/wayground-activities/{activity['id']}"
        preview = client.post(
            f"{root}/preview",
            files={"file": ("results.csv", report, "text/csv")},
        ).json()
        assignments = [
            {"source_row": row["source_row"], "student_id": student_id}
            for row in preview["rows"]
        ]
        saved = client.post(
            f"{root}/results",
            files={"file": ("results.csv", report, "text/csv")},
            data={"assignments": json.dumps(assignments)},
        )
        assert saved.status_code == 422
        assert "más de una vez" in saved.json()["detail"]
        assert client.get(f"/courses/{course['id']}/live-ranking").json()["periods"][2][
            "quiz_count"
        ] == 0

    def test_rejects_untrusted_link_and_unrecognized_report_columns(self, client: TestClient):
        _, course = _teacher_course(client, code="WAYBAD", name="Wayground Invalid")
        _login_as_teacher(client)
        invalid_link = client.post(
            f"/courses/{course['id']}/wayground-activities",
            json={
                "title": "External",
                "external_url": "https://not-wayground.com/session",
            },
        )
        assert invalid_link.status_code == 422
        activity = _create_wayground(client, course["id"])
        invalid_report = client.post(
            f"/courses/{course['id']}/wayground-activities/{activity['id']}/preview",
            files={"file": ("wrong.csv", b"Person,Grade\nAna,50\n", "text/csv")},
        )
        assert invalid_report.status_code == 422

    def test_wayground_import_interface_and_script_are_served(self, client: TestClient):
        page = client.get("/")
        script = client.get("/assets/wayground-activities.js")
        assert page.status_code == 200
        assert 'id="wayground-create-form"' in page.text
        assert 'id="wayground-import-panel"' in page.text
        assert "wayground-activities.js" in page.text
        assert script.status_code == 200
        assert "Cargar resultados" in script.text
        assert "data-wayground-row" in script.text


def test_existing_wayground_results_table_gets_new_export_columns():
    engine = create_engine("sqlite:///:memory:")
    with engine.begin() as connection:
        connection.execute(text("""
            CREATE TABLE wayground_results (
                id INTEGER PRIMARY KEY,
                activity_id INTEGER NOT NULL,
                student_id INTEGER NOT NULL,
                source_name VARCHAR(255) NOT NULL,
                points INTEGER NOT NULL,
                score VARCHAR(100),
                accuracy VARCHAR(100),
                correct VARCHAR(100),
                incorrect VARCHAR(100),
                unattempted VARCHAR(100),
                time_taken VARCHAR(100)
            )
        """))

    try:
        _ensure_columns(engine)
        columns = {
            column["name"] for column in inspect(engine).get_columns("wayground_results")
        }
        assert {
            "source_rank", "first_name", "last_name", "questions_attempted",
            "yet_to_be_graded", "partially_correct", "ungraded", "reported_points",
            "total_points", "started_at", "info", "accommodations",
        } <= columns
    finally:
        engine.dispose()
