"""Operator CLI for invite-only account onboarding and development demo seeding.

Never accepts plaintext passwords via flags or logs credentials/briefs.
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from .auth import create_user_invite
from .catalogue_store import seed_demo_catalogue
from .config import get_settings
from .db import dispose_database, get_session_maker


async def _cmd_invite(args: argparse.Namespace) -> int:
    settings = get_settings()
    session_maker = get_session_maker()
    try:
        async with session_maker() as session:
            invite, raw_token = await create_user_invite(
                session,
                email=args.email,
                role=args.role,
                full_name=args.name,
                business_name=args.business,
            )
        invite_url = f"{settings.public_base_url}/accept-invite?token={raw_token}"
        print(f"Created {invite.role} invite (expires {invite.expires_at.isoformat()}):")
        print(f"  {invite_url}")
        return 0
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        await dispose_database()


async def _cmd_seed_demo(_args: argparse.Namespace) -> int:
    settings = get_settings()
    if settings.is_production:
        print(
            "Refusing to seed fictional demo services in APP_ENV=production. "
            "Configure real services and rates in the Admin Dashboard instead.",
            file=sys.stderr,
        )
        return 1

    session_maker = get_session_maker()
    try:
        async with session_maker() as session:
            seeded = await seed_demo_catalogue(session)
        if seeded:
            print(f"Seeded demo services: {', '.join(seeded)}")
        else:
            print("Demo services are already present.")
        return 0
    finally:
        await dispose_database()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m backend.cli",
        description="Auraa Proposal Portal operator commands",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    invite_cmd = sub.add_parser(
        "invite",
        help="Create a one-time invite link for an admin or client (user sets password in browser).",
    )
    invite_cmd.add_argument("--email", required=True, help="Invitee email address")
    invite_cmd.add_argument(
        "--role",
        required=True,
        choices=["admin", "client"],
        help="Role assigned when the invite is accepted",
    )
    invite_cmd.add_argument("--name", required=True, help="Invitee full name")
    invite_cmd.add_argument(
        "--business",
        default=None,
        help="Optional client business name (for client role)",
    )

    sub.add_parser(
        "seed-demo",
        help="Seed fictional demo services & rates (allowed in development/staging only).",
    )

    args = parser.parse_args(argv)
    if args.command == "invite":
        return asyncio.run(_cmd_invite(args))
    if args.command == "seed-demo":
        return asyncio.run(_cmd_seed_demo(args))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

