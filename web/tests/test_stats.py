"""The numbers on the dashboard."""

from datetime import date, datetime, timedelta

import pytest

from app.charts import nice_ticks
from app.models import Kind
from app.services import events as ev_svc
from app.services.catalog import battery_percent, get_profile
from app.services.stats import build_summary, daily_stats, group_feeds, next_side
from app.timeutil import baby_age, local_day_start, safe_zone, utcnow

NY = safe_zone("America/New_York")


def at(d: date, hour: int, minute: int = 0) -> datetime:
    return local_day_start(d, NY) + timedelta(hours=hour, minutes=minute)


def press(db, slug, when):
    ev, _ = ev_svc.apply_press(db, db.get(Kind, slug), when, source="manual")
    db.commit()
    return ev


def test_left_then_right_is_one_feed(db):
    d = date(2026, 10, 1)
    press(db, "nurse_left", at(d, 10))
    press(db, "nurse_right", at(d, 10, 15))
    press(db, "bottle", at(d, 13))
    feeds = group_feeds(ev_svc.events_between(db, at(d, 0), at(d, 23)))
    assert len(feeds) == 2
    assert feeds[0].sides == ["L", "R"]
    assert feeds[0].label == "Nursing L → R"
    assert next_side(feeds) == "R"  # last nursing feed started on the left


def test_sleep_across_midnight_counts_toward_both_days(db):
    d = date(2026, 10, 1)
    press(db, "sleep", at(d, 22))
    press(db, "sleep", at(d + timedelta(days=1), 6))
    days = daily_stats(db, NY, d, d + timedelta(days=1), now=at(d + timedelta(days=2), 0))
    assert [round(x.sleep_min) for x in days] == [120, 360]
    assert days[0].longest_sleep_min == 480
    assert days[0].naps == 1


def test_dst_day_is_25_hours(db):
    # US clocks fall back on 2026-11-01, so that local day lasts 25 h.
    d = date(2026, 11, 1)
    midnight = at(d, 0)
    for start, end in [(0, 11), (13, 25)]:  # hours after midnight, real elapsed time
        press(db, "sleep", midnight + timedelta(hours=start))
        press(db, "sleep", midnight + timedelta(hours=end) - timedelta(minutes=1))
    days = daily_stats(db, NY, d, d, now=midnight + timedelta(days=2))
    assert round(days[0].sleep_min) == 11 * 60 - 1 + 12 * 60 - 1  # nothing clipped at hour 24


def test_forgotten_sleep_is_capped_and_flagged(db):
    now = utcnow()
    ev = press(db, "sleep", now - timedelta(hours=20))
    assert ev_svc.effective_end(ev, now) == ev.started_at + timedelta(hours=12)
    assert ev_svc.is_stale(ev, now)
    s = build_summary(db, get_profile(db), now)
    assert s.sleeping is None  # a stale session doesn't count as asleep
    assert any("never stopped" in a.text for a in s.alerts)


def test_counts_for_today(db):
    now = utcnow()
    for minutes in (10, 20, 30):
        press(db, "wet", now - timedelta(minutes=minutes))
    press(db, "dirty", now - timedelta(minutes=5))
    s = build_summary(db, get_profile(db), now)
    assert (s.today.wet, s.today.dirty) == (3, 1)
    assert s.last_diaper.kind_slug == "dirty"


def test_deleted_events_are_ignored(db):
    now = utcnow()
    ev = press(db, "wet", now - timedelta(minutes=10))
    ev_svc.delete_event(db, ev)
    assert build_summary(db, get_profile(db), now).today.wet == 0
    ev_svc.restore_event(db, ev)
    assert build_summary(db, get_profile(db), now).today.wet == 1


def test_manual_event_validation(db):
    sleep = db.get(Kind, "sleep")
    now = utcnow()
    with pytest.raises(ev_svc.EventError):
        ev_svc.create_manual(db, sleep, now + timedelta(hours=2), None, None)
    with pytest.raises(ev_svc.EventError):
        ev_svc.create_manual(db, sleep, now - timedelta(hours=1), now - timedelta(hours=2), None)
    with pytest.raises(ev_svc.EventError):
        ev_svc.create_manual(db, db.get(Kind, "wet"), now - timedelta(hours=1), now, None)


@pytest.mark.parametrize(
    ("mv", "pct"),
    [(None, None), (4250, 100), (4200, 100), (3840, 50), (3700, 12), (3270, 0), (3000, 0)],
)
def test_battery_percent(mv, pct):
    assert battery_percent(mv) == pct


def test_nice_ticks():
    assert nice_ticks(8, integer=True) == [0, 5, 10]
    assert nice_ticks(3, integer=True) == [0, 1, 2, 3]
    assert nice_ticks(0, integer=True) == [0, 1]
    assert nice_ticks(16.8, integer=False) == [0, 10, 20]


def test_baby_age():
    born = date(2026, 9, 1)
    assert baby_age(born, date(2026, 9, 6)) == "5 days old"
    assert baby_age(born, date(2026, 10, 16)) == "6 weeks 3 days"
    assert baby_age(born, date(2027, 3, 1)) == "6 months"
    assert baby_age(None, date(2026, 10, 16)) == ""
