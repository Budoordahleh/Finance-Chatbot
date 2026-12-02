"""Tests for the web layer (Flask). Run with:  pytest -v"""
import pytest

from app import create_app


@pytest.fixture()
def client():
    return create_app().test_client()


def test_home_page_loads(client):
    response = client.get("/")
    assert response.status_code == 200 and b"chat-form" in response.data


def test_static_files_served(client):
    assert client.get("/static/chat.js").status_code == 200
    assert client.get("/static/style.css").status_code == 200


def test_health(client):
    assert client.get("/health").get_json()["status"] == "ok"


def test_welcome_has_quick_replies(client):
    data = client.get("/api/welcome").get_json()
    assert "FinBot" in data["reply"] and len(data["quick_replies"]) >= 4


def test_chat_round_trip(client):
    data = client.post("/api/chat", json={"message": "What is income?"}).get_json()
    assert data["rule_id"] == "income"


def test_chat_calculation_with_state(client):
    first = client.post("/api/chat", json={"message": "Calculate my balance", "state": {}}).get_json()
    second = client.post("/api/chat", json={"message": "1000", "state": first["state"]}).get_json()
    third = client.post("/api/chat", json={"message": "600", "state": second["state"]}).get_json()
    assert "400.00" in third["reply"]


@pytest.mark.parametrize("payload", [None, [], "text", {}, {"msg": "x"}])
def test_bad_requests_return_400(client, payload):
    assert client.post("/api/chat", json=payload).status_code == 400


def test_invalid_json_and_wrong_method(client):
    assert client.post("/api/chat", data="not json", content_type="application/json").status_code == 400
    assert client.get("/api/chat").status_code == 405
    assert client.get("/nope").status_code == 404


def test_oversized_request_rejected(client):
    assert client.post("/api/chat", json={"message": "x" * 20000}).status_code == 413


def test_odd_values_do_not_crash(client):
    for message in [None, 5, "", "x" * 600, "<script>alert(1)</script>", "income 1e999 expenses 1"]:
        assert client.post("/api/chat", json={"message": message}).status_code == 200
