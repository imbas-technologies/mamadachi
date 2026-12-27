"""The dashboard pages, its JSON API and the login gate."""

from datetime import timedelta

from sqlalchemy import select

from app.config import get_settings
from app.demo import seed_demo
from app.models import Event
from app.timeutil import utcnow
from tests.conftest import auth


def test_every_page_renders_with_demo_data(client, db):
    seed_demo(db, days=3)
    ev_id = db.scalars(select(Event.id).limit(1)).one()
    for url in ["/", "/log", "/log?cat=sleep", "/log?before=2026-01-01", "/trends", "/trends?days=7",
                "/trends?days=30", "/device", "/settings", f"/events/{ev_id}"]:
        r = client.get(url)
        assert r.status_code == 200, url
    assert "Since last feed" in client.get("/").text


def test_empty_database_renders(client):
    for url in ["/", "/log", "/trends", "/device", "/settings"]:
        assert client.get(url).status_code == 200, url


def test_quick_log_then_undo(client, db):
    r = client.post("/quick", data={"kind": "wet", "next": "/"}, follow_redirects=False)
    assert r.status_code == 303
    ev = db.scalars(select(Event)).one()
    assert ev.source == "manual" and ev.kind_slug == "wet"

    client.post(f"/events/{ev.id}/delete")
    db.refresh(ev)
    assert ev.deleted_at is not None
    client.post(f"/events/{ev.id}/restore")
    db.refresh(ev)
    assert ev.deleted_at is None


def test_quick_log_toggles_sleep(client, db):
    client.post("/quick", data={"kind": "sleep"})
    assert db.scalars(select(Event)).one().ended_at is None
    client.post("/quick", data={"kind": "sleep"})
    db.expire_all()
    assert db.scalars(select(Event)).one().ended_at is not None


def test_manual_event_uses_family_timezone(client, db):
    # 2026-10-01 13:05 in New York (EDT, UTC-4) is 17:05 UTC.
    client.post("/events", data={"kind": "bottle", "started_at": "2026-10-01T13:05", "note": "90 ml"})
    ev = db.scalars(select(Event)).one()
    assert ev.started_at.isoformat() == "2026-10-01T17:05:00+00:00"
    assert ev.note == "90 ml"


def test_edit_event(client, db):
    client.post("/events", data={"kind": "sleep", "started_at": "2026-10-01T13:00"})
    ev = db.scalars(select(Event)).one()
    client.post(f"/events/{ev.id}", data={"kind": "sleep", "started_at": "2026-10-01T13:00",
                                          "ended_at": "2026-10-01T14:30", "note": ""})
    db.refresh(ev)
    assert ev.duration == timedelta(minutes=90)


def test_button_layout_reaches_the_device(client, device):
    client.post("/settings/buttons", data={f"button_{n}": "wet" for n in range(1, 9)})
    body = client.get("/api/v1/device/config", headers=auth(device[1])).json()
    assert {b["kind"] for b in body["buttons"]} == {"wet"}


def test_add_kind(client):
    client.post("/settings/kinds/new", data={"label": "Vitamin D", "category": "health", "emoji": "☀️"})
    kinds = client.get("/api/v1/kinds").json()
    assert any(k["slug"] == "vitamin_d" and k["category"] == "health" for k in kinds)


def test_register_device_shows_token_once(client):
    r = client.post("/device/new", data={"name": "Kitchen"})
    assert "mmd_" in r.text and "Kitchen" in r.text
    assert r.text.count("only once") == 1
    assert "mmd_" not in client.get("/device").text.replace("mmd_…", "")


def test_json_api_crud(client):
    r = client.post("/api/v1/events", json={"kind": "wet"})
    assert r.status_code == 201
    eid = r.json()["id"]
    start = (utcnow() - timedelta(hours=2)).isoformat()
    r = client.patch(f"/api/v1/events/{eid}", json={"kind": "dirty", "started_at": start, "note": "big one"})
    assert r.json()["kind"] == "dirty" and r.json()["note"] == "big one"
    assert len(client.get("/api/v1/events?category=diaper").json()) == 1
    assert client.delete(f"/api/v1/events/{eid}").status_code == 204
    assert client.get("/api/v1/events").json() == []
    assert len(client.get("/api/v1/stats/daily?days=7").json()) == 7


def test_api_rejects_naive_datetimes(client):
    r = client.post("/api/v1/events", json={"kind": "wet", "started_at": "2026-10-01T10:00:00"})
    assert r.status_code == 422


def test_exports(client, db):
    seed_demo(db, days=1)
    csv = client.get("/api/v1/export.csv")
    assert csv.status_code == 200 and csv.text.startswith("id,date,start")
    backup = client.get("/api/v1/export.json").json()
    assert backup["format"] == "mamadachi-backup-1"
    assert backup["events"] and backup["presses"] and backup["device_reports"]
    assert "token_hash" not in str(backup)


def test_password_gate(client):
    get_settings().dashboard_password = "hunter2"
    r = client.get("/", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/login")
    assert client.get("/api/v1/events").status_code == 401
    assert client.post("/login", data={"password": "nope"}).status_code == 401
    r = client.post("/login", data={"password": "hunter2", "next": "/trends"}, follow_redirects=False)
    assert r.headers["location"] == "/trends"
    assert client.get("/").status_code == 200
    assert client.get("/api/v1/events").status_code == 200


def test_device_api_ignores_dashboard_password(client, device):
    get_settings().dashboard_password = "hunter2"
    r = client.post("/api/v1/device/sync", json={"events": []}, headers=auth(device[1]))
    assert r.status_code == 200


def test_cross_site_form_post_is_blocked(client, db):
    r = client.post("/quick", data={"kind": "wet"}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    assert db.scalars(select(Event)).first() is None
    ok = client.post("/quick", data={"kind": "wet"}, headers={"Origin": "http://testserver"})
    assert ok.status_code == 200


def test_health(client):
    assert client.get("/healthz").json()["ok"] is True
    assert client.get("/readyz").json()["database"] == "ok"


def test_unknown_page_is_friendly(client):
    r = client.get("/nope", headers={"Accept": "text/html"})
    assert r.status_code == 404 and "Not found" in r.text


def test_production_refuses_to_start_on_sqlite():
    import pytest
    from fastapi.testclient import TestClient

    from app.main import app

    settings = get_settings()
    saved = (settings.app_env, settings.database_url)
    settings.app_env = "production"
    try:
        if settings.is_sqlite:
            with pytest.raises(RuntimeError, match="DATABASE_URL"):
                with TestClient(app):
                    pass
        settings.database_url = "postgresql+psycopg://x@nowhere/db"  # only checked, never connected
        settings.dashboard_password = "pw"
        with pytest.raises(RuntimeError, match="SECRET_KEY"):
            with TestClient(app):
                pass
    finally:
        settings.app_env, settings.database_url = saved
