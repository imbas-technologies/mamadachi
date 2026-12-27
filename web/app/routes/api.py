"""JSON API for the dashboard's data, for scripts, a future phone app, or a
Google Sheets sync. Uses the same login as the website."""

import csv
import io
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import ButtonMap, Device, DeviceReport, Event, Kind, Press
from ..schemas import DayOut, EventCreate, EventOut, EventUpdate, KindOut
from ..services import events as ev_svc
from ..services.catalog import all_kinds, get_profile
from ..services.stats import daily_stats
from ..timeutil import local_today, safe_zone, unix, utcnow
from ..web import require_api_login

router = APIRouter(prefix="/api/v1", tags=["dashboard"], dependencies=[Depends(require_api_login)])

Db = Annotated[Session, Depends(get_db)]


def event_out(ev: Event) -> EventOut:
    dur = ev.duration
    return EventOut(
        id=ev.id,
        kind=ev.kind_slug,
        label=ev.kind.label,
        emoji=ev.kind.emoji,
        category=ev.kind.category,
        started_at=ev.started_at,
        ended_at=ev.ended_at,
        duration_s=int(dur.total_seconds()) if dur is not None else None,
        note=ev.note,
        source=ev.source,
        device_id=ev.device_id,
        button=ev.button,
        clock_corrected=ev.clock_corrected,
        deleted=ev.deleted_at is not None,
    )


def _aware(dt: datetime | None) -> datetime | None:
    if dt is not None and dt.tzinfo is None:
        raise HTTPException(422, "Datetimes need a timezone, e.g. 2026-10-16T13:05:00-04:00 or ...Z")
    return dt


def _kind(db: Session, slug: str) -> Kind:
    kind = db.get(Kind, slug)
    if kind is None:
        raise HTTPException(422, f"Unknown kind {slug!r}. See GET /api/v1/kinds.")
    return kind


def _event(db: Session, event_id: int) -> Event:
    ev = db.get(Event, event_id)
    if ev is None:
        raise HTTPException(404, "No such event.")
    return ev


@router.get("/kinds", response_model=list[KindOut])
def list_kinds(db: Db) -> list[Kind]:
    return all_kinds(db)


@router.get("/events", response_model=list[EventOut])
def list_events(
    db: Db,
    since: Annotated[datetime | None, Query(description="Only events at or after this time.")] = None,
    until: Annotated[datetime | None, Query(description="Only events before this time.")] = None,
    category: Annotated[str | None, Query(description="sleep, feeding, diaper, ...")] = None,
    kind: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=5000)] = 200,
) -> list[EventOut]:
    """Newest first."""
    evs = ev_svc.search_events(
        db,
        after=_aware(since),
        before=_aware(until),
        categories={category} if category else None,
        kinds={kind} if kind else None,
        limit=limit,
    )
    return [event_out(e) for e in evs]


@router.post("/events", response_model=EventOut, status_code=201)
def create_event(body: EventCreate, db: Db) -> EventOut:
    kind = _kind(db, body.kind)
    started = _aware(body.started_at) or utcnow()
    try:
        if body.ended_at is None and body.started_at is None:
            # "Log it now" behaves like a button press: ends an open session.
            ev, _ = ev_svc.apply_press(db, kind, started, source="manual", note=body.note)
            db.commit()
        else:
            ev = ev_svc.create_manual(db, kind, started, _aware(body.ended_at), body.note)
    except ev_svc.EventError as e:
        raise HTTPException(422, str(e)) from None
    return event_out(ev)


@router.patch("/events/{event_id}", response_model=EventOut)
def update_event(event_id: int, body: EventUpdate, db: Db) -> EventOut:
    ev = _event(db, event_id)
    kind = _kind(db, body.kind) if body.kind else ev.kind
    ended = None if body.clear_end else (_aware(body.ended_at) or ev.ended_at)
    try:
        ev_svc.update_event(
            db,
            ev,
            kind=kind,
            started_at=_aware(body.started_at) or ev.started_at,
            ended_at=ended,
            note=body.note if body.note is not None else ev.note,
        )
    except ev_svc.EventError as e:
        raise HTTPException(422, str(e)) from None
    return event_out(ev)


@router.delete("/events/{event_id}", status_code=204)
def delete_event(event_id: int, db: Db) -> None:
    ev_svc.delete_event(db, _event(db, event_id))


@router.post("/events/{event_id}/restore", response_model=EventOut)
def restore_event(event_id: int, db: Db) -> EventOut:
    ev = _event(db, event_id)
    ev_svc.restore_event(db, ev)
    return event_out(ev)


@router.get("/stats/daily", response_model=list[DayOut])
def stats_daily(db: Db, days: Annotated[int, Query(ge=1, le=366)] = 14) -> list[DayOut]:
    """Per-day totals in the family's timezone, oldest first, today last."""
    tz = safe_zone(get_profile(db).timezone)
    today = local_today(tz)
    return [
        DayOut(
            date=d.day.isoformat(),
            feeds=d.feeds,
            wet=d.wet,
            dirty=d.dirty,
            pump=d.pump,
            sleep_min=round(d.sleep_min),
            longest_sleep_min=round(d.longest_sleep_min),
            counts=dict(d.counts),
        )
        for d in daily_stats(db, tz, today - timedelta(days=days - 1), today)
    ]


# ------------------------------------------------------------------ export / backup


@router.get("/export.csv", tags=["export"])
def export_csv(db: Db) -> StreamingResponse:
    """Every event as a spreadsheet (opens in Excel, Numbers or Google Sheets)."""
    profile = get_profile(db)
    tz = safe_zone(profile.timezone)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(
        ["id", "date", "start", "end", "duration_min", "type", "category", "note", "source",
         "button", "start_utc", "end_utc"]
    )
    rows = db.scalars(select(Event).where(ev_svc.live()).order_by(Event.started_at))
    for ev in rows:
        s = ev.started_at.astimezone(tz)
        e = ev.ended_at.astimezone(tz) if ev.ended_at else None
        w.writerow([
            ev.id,
            s.date().isoformat(),
            s.strftime("%H:%M"),
            e.strftime("%H:%M") if e else "",
            round(ev.duration.total_seconds() / 60) if ev.duration is not None else "",
            ev.kind.label,
            ev.kind.category,
            ev.note or "",
            ev.source,
            ev.button or "",
            ev.started_at.isoformat(),
            ev.ended_at.isoformat() if ev.ended_at else "",
        ])
    name = f"mamadachi-{profile.baby_name.lower().replace(' ', '-')}-{local_today(tz).isoformat()}.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.get("/export.json", tags=["export"])
def export_json(db: Db) -> JSONResponse:
    """A full backup of every table (minus device token hashes)."""
    def dt(v: datetime | None) -> str | None:
        return v.astimezone(timezone.utc).isoformat() if v else None

    profile = get_profile(db)
    data = {
        "exported_at": dt(utcnow()),
        "format": "mamadachi-backup-1",
        "profile": {
            "baby_name": profile.baby_name,
            "birth_date": profile.birth_date.isoformat() if profile.birth_date else None,
            "timezone": profile.timezone,
            "clock_24h": profile.clock_24h,
            "sync_interval_min": profile.sync_interval_min,
        },
        "kinds": [KindOut.model_validate(k).model_dump() for k in all_kinds(db)],
        "buttons": [{"button": b.button, "kind": b.kind_slug} for b in db.scalars(select(ButtonMap))],
        "devices": [
            {"id": d.id, "name": d.name, "created_at": dt(d.created_at), "revoked_at": dt(d.revoked_at),
             "last_seen_at": dt(d.last_seen_at), "firmware": d.firmware}
            for d in db.scalars(select(Device))
        ],
        "events": [
            event_out(e).model_dump(mode="json")
            for e in db.scalars(select(Event).order_by(Event.started_at))
        ],
        "presses": [
            {"device_id": p.device_id, "seq": p.seq, "button": p.button, "device_time": unix(p.device_time),
             "occurred_at": dt(p.occurred_at), "received_at": dt(p.received_at), "role": p.role,
             "event_id": p.event_id}
            for p in db.scalars(select(Press).order_by(Press.id))
        ],
        "device_reports": [
            {"device_id": r.device_id, "received_at": dt(r.received_at), "battery_mv": r.battery_mv,
             "charging": r.charging, "rssi": r.rssi, "clock_skew_s": r.clock_skew_s, "firmware": r.firmware,
             "events_received": r.events_received, "events_new": r.events_new, "extra": r.extra}
            for r in db.scalars(select(DeviceReport).order_by(DeviceReport.id))
        ],
    }
    name = f"mamadachi-backup-{local_today(safe_zone(profile.timezone)).isoformat()}.json"
    return JSONResponse(data, headers={"Content-Disposition": f'attachment; filename="{name}"'})
