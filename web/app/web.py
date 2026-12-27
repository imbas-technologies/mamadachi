"""Shared helpers for the HTML pages: templates, login check, flash messages."""

from pathlib import Path
from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from . import __version__
from .config import get_settings
from .services.catalog import CATEGORIES, battery_percent, get_profile
from .timeutil import Formatter, baby_age, local_today, safe_zone, utcnow

APP_DIR = Path(__file__).resolve().parent

templates = Jinja2Templates(directory=APP_DIR / "templates")
templates.env.globals.update(CATEGORIES=CATEGORIES, app_version=__version__)
templates.env.filters["battery_pct"] = battery_percent

NAV = [
    ("/", "Today"),
    ("/log", "Log"),
    ("/trends", "Trends"),
    ("/device", "Device"),
    ("/settings", "Settings"),
]


class LoginRequired(Exception):
    """Raised by page routes; turned into a redirect to /login in main.py."""


def is_logged_in(request: Request) -> bool:
    return not get_settings().login_required or request.session.get("auth") is True


def require_login(request: Request) -> None:
    if not is_logged_in(request):
        raise LoginRequired()


def require_api_login(request: Request) -> None:
    if not is_logged_in(request):
        raise HTTPException(status_code=401, detail="Log in to the dashboard first.")


def flash(request: Request, text: str, *, level: str = "ok", undo: str | None = None) -> None:
    """Show a one-time message on the next page. `undo` is a POST URL for an Undo button."""
    request.session.setdefault("flash", []).append({"text": text, "level": level, "undo": undo})


def redirect(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


def formatter(db: Session) -> Formatter:
    profile = get_profile(db)
    return Formatter(safe_zone(profile.timezone), profile.clock_24h)


def render(request: Request, db: Session, template: str, status_code: int = 200, **ctx: Any) -> HTMLResponse:
    profile = get_profile(db)
    f = Formatter(safe_zone(profile.timezone), profile.clock_24h)
    now = utcnow()
    today = local_today(f.tz, now)
    settings = get_settings()
    base = {
        "profile": profile,
        "f": f,
        "now": now,
        "today": today,
        "age": baby_age(profile.birth_date, today),
        "nav": NAV,
        "path": request.url.path,
        "flashes": request.session.pop("flash", []),
        "logged_in": is_logged_in(request),
        "login_required": settings.login_required,
        "is_production": settings.is_production,
    }
    base.update(ctx)
    return templates.TemplateResponse(request, template, base, status_code=status_code)
