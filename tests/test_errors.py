import psycopg
from fastapi import FastAPI, Query
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.errors import register_error_handlers
from app.jobs.common import should_alert


class Body(BaseModel):
    note: str


def make_client() -> TestClient:
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/limit")
    def limit(n: int = Query(1, ge=1)):
        return {"n": n}

    @app.post("/body")
    def body(b: Body):
        return {"ok": True}

    @app.get("/boom")
    def boom():
        raise RuntimeError("secret internals")

    @app.get("/db")
    def db():
        raise psycopg.OperationalError("password=hunter2 host=internal")

    return TestClient(app, raise_server_exceptions=False)


client = make_client()


def test_validation_error_has_one_shape():
    r = client.get("/limit?n=0")
    body = r.json()
    assert r.status_code == 422
    assert set(body) == {"error", "details"}
    assert body["details"] == [{"field": "n", "problem": "Input should be greater than or equal to 1"}]


def test_missing_body_field_is_named():
    r = client.post("/body", json={})
    assert r.status_code == 422
    assert r.json()["details"][0]["field"] == "note"


def test_invalid_json_is_a_clean_422():
    r = client.post("/body", content="not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 422
    assert "error" in r.json()


def test_unknown_route_uses_the_same_shape():
    r = client.get("/nope")
    assert r.status_code == 404
    assert r.json() == {"error": "Not Found"}


def test_wrong_method_uses_the_same_shape():
    r = client.delete("/limit")
    assert r.status_code == 405
    assert "error" in r.json()


def test_unexpected_error_hides_internals():
    r = client.get("/boom")
    assert r.status_code == 500
    assert r.json() == {"error": "Internal server error"}
    assert "secret" not in r.text


def test_database_down_is_a_503_without_details():
    r = client.get("/db")
    assert r.status_code == 503
    assert "hunter2" not in r.text and "internal" not in r.text


def test_alert_rules():
    assert should_alert("done", 0) is False
    assert should_alert("done", 2) is True
    assert should_alert("stopped", 0) is True
    assert should_alert("failed", 0) is True