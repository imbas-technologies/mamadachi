"""Command-line helpers.

    python -m app.cli migrate                 apply database migrations
    python -m app.cli create-device "Name"    register a device, print its token
    python -m app.cli seed-demo --days 21     fill the database with fake newborn data
    python -m app.cli reset --yes             delete ALL events, presses and devices
"""

import argparse
import sys

from sqlalchemy import delete

from .db import SessionLocal
from .main import run_migrations
from .models import Device, DeviceReport, Event, Press
from .services.catalog import ensure_defaults


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("migrate", help="apply database migrations")
    cd = sub.add_parser("create-device", help="register a device and print its token")
    cd.add_argument("name", nargs="?", default="Mamadachi")
    sd = sub.add_parser("seed-demo", help="add a demo device with N days of fake presses")
    sd.add_argument("--days", type=int, default=21)
    sd.add_argument("--seed", type=int, default=7)
    rs = sub.add_parser("reset", help="delete all events, presses, devices and reports")
    rs.add_argument("--yes", action="store_true", help="really do it")
    args = p.parse_args(argv)

    run_migrations()
    with SessionLocal() as db:
        ensure_defaults(db)
        if args.cmd == "migrate":
            print("Database is up to date.")
        elif args.cmd == "create-device":
            from .services.ingest import create_device

            dev, token = create_device(db, args.name)
            print(f"Device #{dev.id} {dev.name!r} created.")
            print(f"Token (shown once): {token}")
        elif args.cmd == "seed-demo":
            from .demo import seed_demo

            n = seed_demo(db, days=args.days, seed=args.seed)
            print(f"Replayed {n} demo presses over {args.days} days.")
        elif args.cmd == "reset":
            if not args.yes:
                print("This deletes every event, press, device and sync report. Re-run with --yes.")
                return 1
            for model in (Press, Event, DeviceReport, Device):
                db.execute(delete(model))
            db.commit()
            print("All events, presses, devices and reports deleted. Settings were kept.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
