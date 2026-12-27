"""The device API: the part the firmware depends on."""

from datetime import timedelta

from sqlalchemy import func, select

from app.models import Event, Press
from app.timeutil import unix, utcnow
from tests.conftest import auth

URL = "/api/v1/device/sync"


def sync(client, token, events, device_time=None, **extra):
    body = {"device_time": device_time if device_time is not None else unix(utcnow()), "events": events, **extra}
    return client.post(URL, json=body, headers=auth(token))


def test_needs_a_valid_token(client, device):
    assert client.post(URL, json={"events": []}).status_code == 401
    assert client.post(URL, json={"events": []}, headers=auth("mmd_wrong")).status_code == 401
    assert sync(client, device[1], []).status_code == 200


def test_revoked_device_is_rejected(client, db, device):
    dev, token = device
    dev.revoked_at = utcnow()
    db.commit()
    assert sync(client, token, []).status_code == 401


def test_stores_presses_once(client, db, device):
    _, token = device
    t = unix(utcnow() - timedelta(hours=1))
    events = [
        {"seq": 1, "time": t, "button": 4},
        {"seq": 2, "time": t + 60, "button": 5},
        {"seq": 3, "time": t + 120, "button": 3},
    ]
    r = sync(client, token, events, battery_mv=3950, rssi=-60, firmware="0.1.0")
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["received"], body["stored"], body["duplicates"], body["ack_seq"]) == (3, 3, 0, 3)

    # The response got lost and the device retries the same batch: nothing doubles.
    r2 = sync(client, token, events)
    assert (r2.json()["stored"], r2.json()["duplicates"]) == (0, 3)
    assert db.scalar(select(func.count()).select_from(Event)) == 3
    assert db.scalar(select(func.count()).select_from(Press)) == 3


def test_seq_counter_reset_is_not_mistaken_for_a_retry(client, db, device):
    _, token = device
    t = unix(utcnow() - timedelta(hours=2))
    sync(client, token, [{"seq": 1, "time": t, "button": 4}])
    # Reflashed device: counter starts at 1 again, but it's a new press.
    r = sync(client, token, [{"seq": 1, "time": t + 3600, "button": 4}])
    assert r.json()["stored"] == 1
    assert db.scalar(select(func.count()).select_from(Event)) == 2


def test_sleep_presses_pair_into_one_session(client, db, device):
    _, token = device
    t = unix(utcnow() - timedelta(hours=3))
    r = sync(client, token, [{"seq": 1, "time": t, "button": 6}, {"seq": 2, "time": t + 5400, "button": 6}])
    assert r.json()["stored"] == 2
    sleeps = db.scalars(select(Event).where(Event.kind_slug == "sleep")).all()
    assert len(sleeps) == 1
    assert sleeps[0].duration == timedelta(minutes=90)
    roles = [p.role for p in db.scalars(select(Press).order_by(Press.seq))]
    assert roles == ["start", "end"]


def test_sleep_start_and_stop_in_separate_syncs(client, db, device):
    _, token = device
    t = unix(utcnow() - timedelta(hours=3))
    sync(client, token, [{"seq": 1, "time": t, "button": 6}])
    body = sync(client, token, []).json()
    assert [o["kind"] for o in body["status"]["open"]] == ["sleep"]
    sync(client, token, [{"seq": 2, "time": t + 3600, "button": 6}])
    ev = db.scalars(select(Event)).one()
    assert ev.duration == timedelta(hours=1)


def test_forgotten_stop_starts_a_new_session(client, db, device):
    _, token = device
    t = unix(utcnow() - timedelta(hours=20))
    # 13 h later is past sleep's 12 h auto-close, so this is a new nap, not a 13 h one.
    sync(client, token, [{"seq": 1, "time": t, "button": 6}, {"seq": 2, "time": t + 13 * 3600, "button": 6}])
    sleeps = db.scalars(select(Event).order_by(Event.started_at)).all()
    assert len(sleeps) == 2
    assert all(s.ended_at is None for s in sleeps)


def test_wrong_device_clock_is_corrected(client, db, device):
    _, token = device
    real_now = utcnow()
    device_now = real_now - timedelta(days=1)  # RTC lost a day
    pressed = device_now - timedelta(hours=1)
    r = sync(client, token, [{"seq": 1, "time": unix(pressed), "button": 4}], device_time=unix(device_now))
    body = r.json()
    assert body["clock_corrected"] is True
    assert abs(body["clock_skew_s"] - 86400) < 5
    assert abs(body["server_time"] - unix(real_now)) < 5
    ev = db.scalars(select(Event)).one()
    assert ev.clock_corrected
    assert abs((ev.started_at - (real_now - timedelta(hours=1))).total_seconds()) < 5


def test_small_clock_drift_is_left_alone(client, db, device):
    _, token = device
    now = utcnow()
    pressed = unix(now - timedelta(minutes=30))
    r = sync(client, token, [{"seq": 1, "time": pressed, "button": 4}], device_time=unix(now) - 30)
    assert r.json()["clock_corrected"] is False
    assert unix(db.scalars(select(Event)).one().started_at) == pressed


def test_unassigned_button_is_kept_not_dropped(client, db, device):
    _, token = device
    r = sync(client, token, [{"seq": 1, "time": unix(utcnow()) - 60, "button": 9}])
    assert r.status_code == 200
    ev = db.scalars(select(Event)).one()
    assert ev.kind_slug == "other"
    assert "Button 9" in ev.note


def test_response_tells_the_device_what_to_show(client, device):
    _, token = device
    t = unix(utcnow() - timedelta(minutes=40))
    body = sync(client, token, [{"seq": 1, "time": t, "button": 1}, {"seq": 2, "time": t + 300, "button": 4}]).json()
    assert [b["kind"] for b in body["buttons"]] == [
        "nurse_left", "nurse_right", "bottle", "wet", "dirty", "sleep", "pump", "medicine",
    ]
    assert body["buttons"][5]["mode"] == "duration"
    status = body["status"]
    assert status["last_feed"]["kind"] == "nurse_left"
    assert status["last_feed"]["time"] == t
    assert status["next_side"] == "R"
    assert status["last_diaper"]["short"] == "Wet"
    assert body["sync_interval_s"] == 3600
    assert body["tz_offset_s"] in (-4 * 3600, -5 * 3600)  # America/New_York
    assert len(body["config_version"]) == 8


def test_bad_payload_is_a_422(client, device):
    _, token = device
    r = client.post(URL, json={"events": [{"seq": 1, "time": 5, "button": -1}]}, headers=auth(token))
    assert r.status_code == 422
    r = client.post(URL, json={"events": [{"time": 5, "button": 1}]}, headers=auth(token))
    assert r.status_code == 422


def test_telemetry_is_recorded(client, db, device):
    dev, token = device
    sync(client, token, [], battery_mv=3800, rssi=-70, charging=True, firmware="0.2.0", diag={"wake": "timer"})
    db.refresh(dev)
    assert (dev.battery_mv, dev.rssi, dev.charging, dev.firmware) == (3800, -70, True, "0.2.0")
    assert dev.last_seen_at is not None


def test_config_endpoint(client, device):
    r = client.get("/api/v1/device/config", headers=auth(device[1]))
    assert r.status_code == 200
    assert r.json()["received"] == 0
