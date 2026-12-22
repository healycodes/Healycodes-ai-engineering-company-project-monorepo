from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from conftest import register_and_login
from main import app
from routes.incidents import reset_last_result

SAMPLE = Path(__file__).resolve().parents[3] / "scripts" / "incidents-nexova.csv"
client = TestClient(app)
client.headers.update(register_and_login(client))  # incident routes need a token


@pytest.fixture(autouse=True)
def clean_state():
    reset_last_result()
    yield
    reset_last_result()


def upload(content: bytes, name="incidents.csv", ctype="text/csv"):
    return client.post("/api/incidents/analyze", files={"file": (name, content, ctype)})


def test_sample_matches_briefing():
    res = upload(SAMPLE.read_bytes(), "incidents-nexova.csv")
    assert res.status_code == 200
    body = res.json()
    assert body["totals"] == {"total_records": 100, "valid_records": 96, "invalid_records": 4}
    assert {r["label"]: r["count"] for r in body["invalid_by_rule"]} == {
        "Missing client_company": 1,
        "Invalid or missing category": 1,
        "Invalid or missing email": 1,
        "Closed ticket, no score": 1,
    }
    assert {c["category"]: c["count"] for c in body["by_category"]} == {
        "TECHNICAL": 28, "BILLING": 18, "ACCESS": 21, "HR_QUERY": 17, "COMPLAINT": 12}
    assert {s["status"]: s["count"] for s in body["by_status"]} == {
        "OPEN": 27, "CLOSED": 56, "DISCARDED": 13}
    sat = body["satisfaction"]
    assert sat["average"] == 3.84
    assert sat["scored_tickets"] == 56
    assert [d["count"] for d in sat["distribution"]] == [2, 5, 10, 22, 17]


def test_no_email_in_any_output():
    res = upload(SAMPLE.read_bytes())
    assert "@" not in res.text
    export = client.get("/api/incidents/results/export")
    assert "@" not in export.text


def test_export_after_analysis():
    upload(SAMPLE.read_bytes())
    res = client.get("/api/incidents/results/export")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/csv")
    assert "attachment" in res.headers["content-disposition"]
    lines = res.text.strip().splitlines()
    assert lines[0] == "section,metric,value"
    assert "satisfaction,average_score,3.84" in lines


def test_export_without_analysis_is_404():
    assert client.get("/api/incidents/results/export").status_code == 404


def test_empty_file_is_400():
    res = upload(b"")
    assert res.status_code == 400
    assert res.json()["detail"] == "The file is empty."


def test_wrong_extension_is_415():
    assert upload(b"hello", "notes.txt", "text/plain").status_code == 415


def test_wrong_columns_is_422():
    res = upload(b"a,b,c\n1,2,3\n")
    assert res.status_code == 422
    assert "Missing columns" in res.json()["detail"]


def test_header_only_is_422():
    header = SAMPLE.read_text().splitlines()[0].encode()
    assert upload(header + b"\n").status_code == 422


def test_non_utf8_is_422():
    assert upload("ticket_id;é".encode("latin-1")).status_code == 422
