"""Dashboard pages: Today, Log (history + edit), Trends."""

from datetime import date, timedelta
from typing import Annotated
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from ..charts import column_chart
from ..db import get_db
from ..models import Event, Kind
from ..services import events as ev_svc
from ..services.catalog import CATEGORIES, all_kinds, button_map, get_profile
from ..services.stats import averages, build_summary, daily_stats, feed_intervals, group_feeds, rhythm
from ..timeutil import fmt_duration, local_day_bounds, local_today, parse_local_input, utcnow
from ..web import flash, formatter, redirect, render, require_login

router = APIRouter(dependencies=[Depends(require_login)], include_in_schema=False)

Db = Annotated[Session, Depends(get_db)]


def _safe_next(url: str | None, default: str = "/") -> str:
    return url if url and url.startswith("/") and not url.startswith("//") else default


def _get_event(db: Session, event_id: int) -> Event:
    ev = db.get(Event, event_id)
    if ev is None:
        raise HTTPException(404, "No such event")
    return ev


def _get_kind(db: Session, slug: str) -> Kind:
    kind = db.get(Kind, slug)
    if kind is None:
        raise HTTPException(400, "Unknown event type")
    return kind


# ------------------------------------------------------------------ Today


@router.get("/", response_class=HTMLResponse)
def today(request: Request, db: Db) -> HTMLResponse:
    profile = get_profile(db)
    f = formatter(db)
    s = build_summary(db, profile)
    day = local_today(f.tz, s.now)
    quick = [k for k in all_kinds(db, active_only=True)]
    on_buttons = {k.slug for k in button_map(db).values() if k}
    quick.sort(key=lambda k: (k.slug not in on_buttons, k.sort_order))
    return render(
        request,
        db,
        "today.html",
        s=s,
        quick=quick,
        open_slugs={e.kind_slug for e in s.open},
        row=rhythm(db, f.tz, f, day, day, s.now)[0],
    )


@router.post("/quick")
def quick_log(request: Request, db: Db, kind: Annotated[str, Form()], next: Annotated[str, Form()] = "/") -> RedirectResponse:
    """One tap = one button press, same rules as the device."""
    k = _get_kind(db, kind)
    f = formatter(db)
    ev, role = ev_svc.apply_press(db, k, utcnow(), source="manual")
    db.commit()
    if role == "end":
        flash(request, f"{k.emoji} {k.label} ended · {fmt_duration(ev.duration.total_seconds())}")
    elif role == "start":
        flash(request, f"{k.emoji} {k.label} started at {f.time(ev.started_at)}", undo=f"/events/{ev.id}/delete")
    else:
        flash(request, f"{k.emoji} {k.label} logged at {f.time(ev.started_at)}", undo=f"/events/{ev.id}/delete")
    return redirect(_safe_next(next))


# ------------------------------------------------------------------ Log


DAYS_PER_PAGE = 7


@router.get("/log", response_class=HTMLResponse)
def log(request: Request, db: Db, before: str | None = None, cat: str | None = None) -> HTMLResponse:
    f = formatter(db)
    today_d = local_today(f.tz)
    try:
        last_day = min(date.fromisoformat(before), today_d) if before else today_d
    except ValueError:
        last_day = today_d
    first_day = last_day - timedelta(days=DAYS_PER_PAGE - 1)
    start, _ = local_day_bounds(first_day, f.tz)
    _, end = local_day_bounds(last_day, f.tz)
    cats = {cat} if cat in CATEGORIES else None
    events = [e for e in ev_svc.events_between(db, start, end, categories=cats) if e.started_at >= start]

    by_day: dict[date, list[Event]] = {}
    for ev in reversed(events):
        by_day.setdefault(f.local(ev.started_at).date(), []).append(ev)
    stats = {d.day: d for d in daily_stats(db, f.tz, first_day, last_day)}
    days = [(d, by_day.get(d, []), stats[d]) for d in sorted(stats, reverse=True)]

    return render(
        request,
        db,
        "log.html",
        days=days,
        cat=cat if cats else None,
        kinds=all_kinds(db, active_only=True),
        newer=(last_day + timedelta(days=DAYS_PER_PAGE)).isoformat() if last_day < today_d else None,
        older=(first_day - timedelta(days=1)).isoformat(),
        default_start=f.input_value(utcnow()),
    )


@router.post("/events")
def create_event(
    request: Request,
    db: Db,
    kind: Annotated[str, Form()],
    started_at: Annotated[str, Form()],
    ended_at: Annotated[str, Form()] = "",
    note: Annotated[str, Form()] = "",
) -> RedirectResponse:
    k = _get_kind(db, kind)
    f = formatter(db)
    try:
        start = parse_local_input(started_at, f.tz) or utcnow()
        end = parse_local_input(ended_at, f.tz) if k.is_duration else None
        ev = ev_svc.create_manual(db, k, start, end, note.strip())
    except (ev_svc.EventError, ValueError) as e:
        flash(request, str(e), level="error")
        return redirect("/log")
    flash(request, f"{k.emoji} {k.label} added for {f.when(ev.started_at)}", undo=f"/events/{ev.id}/delete")
    return redirect("/log")


@router.get("/events/{event_id}", response_class=HTMLResponse)
def edit_event(request: Request, db: Db, event_id: int) -> HTMLResponse:
    ev = _get_event(db, event_id)
    return render(request, db, "event_edit.html", ev=ev, kinds=all_kinds(db))


@router.post("/events/{event_id}")
def save_event(
    request: Request,
    db: Db,
    event_id: int,
    kind: Annotated[str, Form()],
    started_at: Annotated[str, Form()],
    ended_at: Annotated[str, Form()] = "",
    note: Annotated[str, Form()] = "",
) -> RedirectResponse:
    ev = _get_event(db, event_id)
    k = _get_kind(db, kind)
    f = formatter(db)
    try:
        start = parse_local_input(started_at, f.tz)
        if start is None:
            raise ev_svc.EventError("A start time is needed.")
        ev_svc.update_event(db, ev, kind=k, started_at=start, ended_at=parse_local_input(ended_at, f.tz), note=note.strip())
    except (ev_svc.EventError, ValueError) as e:
        flash(request, str(e), level="error")
        return redirect(f"/events/{event_id}")
    flash(request, "Saved.")
    return redirect(f"/log?before={f.local(ev.started_at).date().isoformat()}")


@router.post("/events/{event_id}/end")
def end_event(request: Request, db: Db, event_id: int, next: Annotated[str, Form()] = "/") -> RedirectResponse:
    ev = _get_event(db, event_id)
    try:
        ev_svc.end_session(db, ev)
        flash(request, f"{ev.kind.emoji} {ev.kind.label} ended · {fmt_duration(ev.duration.total_seconds())}")
    except ev_svc.EventError as e:
        flash(request, str(e), level="error")
    return redirect(_safe_next(next))


@router.post("/events/{event_id}/delete")
def delete_event(request: Request, db: Db, event_id: int) -> RedirectResponse:
    ev = _get_event(db, event_id)
    ev_svc.delete_event(db, ev)
    flash(request, f"Deleted {ev.kind.label}.", undo=f"/events/{ev.id}/restore")
    return redirect(_back(request, event_id, "/log"))


@router.post("/events/{event_id}/restore")
def restore_event(request: Request, db: Db, event_id: int) -> RedirectResponse:
    ev = _get_event(db, event_id)
    ev_svc.restore_event(db, ev)
    flash(request, f"Restored {ev.kind.label}.")
    return redirect(_back(request, event_id, "/log"))


def _back(request: Request, event_id: int, fallback: str) -> str:
    """The page the button was on, unless that's the event's own edit page."""
    parts = urlsplit(request.headers.get("referer", ""))
    path = parts.path + (f"?{parts.query}" if parts.query else "")
    if not path.startswith("/") or path.startswith("//") or path.startswith(f"/events/{event_id}"):
        return fallback
    return path


# ------------------------------------------------------------------ Trends


RANGES = (7, 14, 30)


@router.get("/trends", response_class=HTMLResponse)
def trends(request: Request, db: Db, days: int = 14) -> HTMLResponse:
    days = days if days in RANGES else 14
    f = formatter(db)
    now = utcnow()
    last = local_today(f.tz, now)
    first = last - timedelta(days=days - 1)
    stats = daily_stats(db, f.tz, first, last, now)
    avg = averages(stats[:-1] or stats)  # today is still in progress
    start, _ = local_day_bounds(first, f.tz)
    feeds = group_feeds(ev_svc.events_between(db, start, now, categories={"feeding"}))
    intervals = feed_intervals(feeds)

    def fmt_count(v: float) -> str:
        return f"{v:g}"

    def fmt_hours(v: float) -> str:
        return f"{v:.1f} h"

    def avg_text(key: str, fmt) -> str:  # noqa: ANN001
        v = avg.get(key)
        return f"Average {fmt(v)} a day" if v is not None else "No data yet"

    charts = [
        column_chart("feeds", "Feeds per day", "feeding", stats, lambda d: d.feeds, fmt_count, f,
                     summary=avg_text("feeds", lambda v: f"{v:.1f}")),
        column_chart("sleep", "Sleep per day", "sleep", stats, lambda d: round(d.sleep_h, 1), fmt_hours, f,
                     integer=False, summary=avg_text("sleep_min", lambda v: fmt_duration(v * 60))),
        column_chart("wet", "Wet diapers per day", "diaper", stats, lambda d: d.wet, fmt_count, f,
                     summary=avg_text("wet", lambda v: f"{v:.1f}")),
        column_chart("dirty", "Dirty diapers per day", "diaper", stats, lambda d: d.dirty, fmt_count, f,
                     summary=avg_text("dirty", lambda v: f"{v:.1f}")),
    ]
    longest = max(stats, key=lambda d: d.longest_sleep_min, default=None)
    return render(
        request,
        db,
        "trends.html",
        days=days,
        ranges=RANGES,
        stats=list(reversed(stats)),
        charts=charts,
        rows=rhythm(db, f.tz, f, first, last, now),
        avg=avg,
        median_interval=sorted(intervals)[len(intervals) // 2] if intervals else None,
        longest=longest if longest and longest.longest_sleep_min > 0 else None,
    )
