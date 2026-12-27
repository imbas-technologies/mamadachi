"""Device management and Settings pages."""

import re
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..charts import battery_chart
from ..db import get_db
from ..models import ButtonMap, Device, DeviceReport, Kind, Press
from ..services.catalog import CATEGORIES, NUM_BUTTONS, all_kinds, battery_percent, button_map, get_profile
from ..services.ingest import create_device, rotate_token
from ..timeutil import is_valid_zone, utcnow, zone_choices
from ..web import flash, formatter, redirect, render, require_login

router = APIRouter(dependencies=[Depends(require_login)], include_in_schema=False)

Db = Annotated[Session, Depends(get_db)]

BATTERY_DAYS = 30


def signal_quality(rssi: int | None) -> str:
    if rssi is None:
        return ""
    if rssi >= -55:
        return "excellent"
    if rssi >= -67:
        return "good"
    if rssi >= -75:
        return "fair"
    return "weak"


# ------------------------------------------------------------------ Device


def _device_page(request: Request, db: Session, new_token: str | None = None, new_device: Device | None = None) -> HTMLResponse:
    f = formatter(db)
    now = utcnow()
    devices = list(db.scalars(select(Device).order_by(Device.revoked_at.is_not(None), Device.created_at)))
    press_counts = dict(db.execute(select(Press.device_id, func.count()).group_by(Press.device_id)).all())
    since = now - timedelta(days=BATTERY_DAYS)
    cards = []
    for dev in devices:
        reports = list(
            db.scalars(
                select(DeviceReport)
                .where(DeviceReport.device_id == dev.id, DeviceReport.received_at >= since)
                .order_by(DeviceReport.received_at)
            )
        )
        cards.append(
            {
                "dev": dev,
                "battery_pct": battery_percent(dev.battery_mv),
                "signal": signal_quality(dev.rssi),
                "presses": press_counts.get(dev.id, 0),
                "chart": battery_chart(reports, f, since, now),
                "log": list(reversed(reports[-15:])),
            }
        )
    base = str(request.base_url).rstrip("/")
    if request.headers.get("x-forwarded-proto") == "https":
        base = base.replace("http://", "https://", 1)
    return render(
        request,
        db,
        "device.html",
        cards=cards,
        new_token=new_token,
        new_device=new_device,
        base_url=base,
        buttons=button_map(db),
        battery_days=BATTERY_DAYS,
    )


def _get_device(db: Session, device_id: int) -> Device:
    dev = db.get(Device, device_id)
    if dev is None:
        raise HTTPException(404, "No such device")
    return dev


@router.get("/device", response_class=HTMLResponse)
def device_page(request: Request, db: Db) -> HTMLResponse:
    return _device_page(request, db)


@router.post("/device/new", response_class=HTMLResponse)
def device_new(request: Request, db: Db, name: Annotated[str, Form()] = "Mamadachi") -> HTMLResponse:
    dev, token = create_device(db, name[:80])
    # Rendered straight away (no redirect): the token is shown exactly once.
    return _device_page(request, db, new_token=token, new_device=dev)


@router.post("/device/{device_id}/rotate", response_class=HTMLResponse)
def device_rotate(request: Request, db: Db, device_id: int) -> HTMLResponse:
    dev = _get_device(db, device_id)
    token = rotate_token(db, dev)
    return _device_page(request, db, new_token=token, new_device=dev)


@router.post("/device/{device_id}/revoke")
def device_revoke(request: Request, db: Db, device_id: int) -> RedirectResponse:
    dev = _get_device(db, device_id)
    dev.revoked_at = utcnow()
    db.commit()
    flash(request, f"{dev.name} can no longer sync. Its events stay in the log.")
    return redirect("/device")


@router.post("/device/{device_id}/rename")
def device_rename(request: Request, db: Db, device_id: int, name: Annotated[str, Form()]) -> RedirectResponse:
    dev = _get_device(db, device_id)
    if name.strip():
        dev.name = name.strip()[:80]
        db.commit()
        flash(request, "Renamed.")
    return redirect("/device")


# ------------------------------------------------------------------ Settings


@router.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request, db: Db) -> HTMLResponse:
    return render(
        request,
        db,
        "settings.html",
        kinds=all_kinds(db),
        buttons=button_map(db),
        zones=zone_choices(),
        categories=CATEGORIES,
    )


@router.post("/settings/profile")
def save_profile(
    request: Request,
    db: Db,
    baby_name: Annotated[str, Form()],
    timezone: Annotated[str, Form()],
    birth_date: Annotated[str, Form()] = "",
    clock_24h: Annotated[bool, Form()] = False,
    sync_interval_min: Annotated[int, Form(ge=5, le=24 * 60)] = 60,
) -> RedirectResponse:
    p = get_profile(db)
    if not is_valid_zone(timezone):
        flash(request, f"Unknown timezone {timezone!r}.", level="error")
        return redirect("/settings")
    try:
        bd = date.fromisoformat(birth_date) if birth_date else None
    except ValueError:
        flash(request, "That birth date doesn't look right.", level="error")
        return redirect("/settings")
    p.baby_name = baby_name.strip()[:80] or "Baby"
    p.timezone = timezone
    p.birth_date = bd
    p.clock_24h = clock_24h
    p.sync_interval_min = sync_interval_min
    db.commit()
    flash(request, "Profile saved.")
    return redirect("/settings")


@router.post("/settings/timezone")
def set_timezone(request: Request, db: Db, timezone: Annotated[str, Form()], next: Annotated[str, Form()] = "/") -> RedirectResponse:
    """One-click fix from the "your browser is in another timezone" banner."""
    if is_valid_zone(timezone):
        get_profile(db).timezone = timezone
        db.commit()
        flash(request, f"Timezone set to {timezone}.")
    return redirect(next if next.startswith("/") and not next.startswith("//") else "/")


@router.post("/settings/buttons")
async def save_buttons(request: Request, db: Db) -> RedirectResponse:
    form = await request.form()
    valid = {k.slug for k in all_kinds(db)}
    for n in range(1, NUM_BUTTONS + 1):
        slug = str(form.get(f"button_{n}", ""))
        row = db.get(ButtonMap, n) or ButtonMap(button=n)
        row.kind_slug = slug if slug in valid else None
        db.add(row)
    db.commit()
    flash(request, "Button layout saved. The device picks it up at its next sync.")
    return redirect("/settings#buttons")


@router.post("/settings/kinds")
async def save_kinds(request: Request, db: Db) -> RedirectResponse:
    form = await request.form()
    for kind in all_kinds(db):
        p = f"{kind.slug}__"
        if f"{p}label" not in form:
            continue
        kind.label = str(form[f"{p}label"]).strip()[:40] or kind.label
        kind.short = str(form.get(f"{p}short", "")).strip()[:10] or kind.label[:10]
        kind.emoji = str(form.get(f"{p}emoji", "")).strip()[:8]
        kind.mode = "duration" if form.get(f"{p}mode") == "duration" else "instant"
        raw_max = str(form.get(f"{p}max", "")).strip()
        kind.max_minutes = int(raw_max) if raw_max.isdigit() and int(raw_max) > 0 else None
        kind.active = form.get(f"{p}active") == "on" or kind.slug == "other"
    db.commit()
    flash(request, "Event types saved.")
    return redirect("/settings#kinds")


@router.post("/settings/kinds/new")
def add_kind(
    request: Request,
    db: Db,
    label: Annotated[str, Form()],
    category: Annotated[str, Form()],
    emoji: Annotated[str, Form()] = "",
    mode: Annotated[str, Form()] = "instant",
) -> RedirectResponse:
    label = label.strip()[:40]
    slug = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")[:32] or "custom"
    base, n = slug, 2
    while db.get(Kind, slug) is not None:
        slug, n = f"{base[:29]}_{n}", n + 1
    max_order = db.scalar(select(func.max(Kind.sort_order))) or 0
    db.add(
        Kind(
            slug=slug,
            label=label or "Custom",
            short=label[:10] or "Custom",
            emoji=emoji.strip()[:8],
            category=category if category in CATEGORIES else "other",
            mode="duration" if mode == "duration" else "instant",
            max_minutes=180 if mode == "duration" else None,
            sort_order=max_order + 10,
        )
    )
    db.commit()
    flash(request, f"Added {label}. Assign it to a button above if you like.")
    return redirect("/settings#kinds")
