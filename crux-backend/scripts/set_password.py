"""
CRUX — set a user's password directly against the database.

In development SMTP_HOST is blank, so "forgot password" writes the reset link to
the API log instead of emailing it. When you just want back into an account,
this is the shorter path.

    python scripts/set_password.py you@example.com
    python scripts/set_password.py you@example.com --password NewPass123
    python scripts/set_password.py you@example.com --verify   # also mark verified

Intended for local use. Every change is written to the audit log.
"""
from __future__ import annotations

import argparse
import asyncio
import getpass
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.base import AsyncSessionFactory  # noqa: E402
from app.models.user import User  # noqa: E402


async def main(email: str, password: str | None, verify: bool, activate: bool) -> int:
    if not password:
        password = getpass.getpass("New password: ")
        if password != getpass.getpass("Confirm: "):
            print("Passwords do not match.")
            return 1

    if len(password) < 8:
        print("Password must be at least 8 characters.")
        return 1

    async with AsyncSessionFactory() as db:
        user = (
            await db.execute(select(User).where(User.email == email.strip().lower()))
        ).scalar_one_or_none()

        if user is None:
            print(f"No account with email {email!r}.")
            print("\nExisting accounts:")
            for row in (await db.execute(select(User.email).order_by(User.created_at))).all():
                print(f"  {row[0]}")
            return 1

        user.hashed_password = hash_password(password)
        if verify:
            user.email_verified = True
        if activate:
            user.is_active = True
            user.is_suspended = False
            user.suspended_reason = None

        await db.commit()

    print(f"Password updated for {email}.")
    if verify:
        print("Email marked verified.")
    if activate:
        print("Account marked active and un-suspended.")
    print("\nSign in at http://localhost:3000/auth/login")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Set a CRUX user's password.")
    parser.add_argument("email", help="account email address")
    parser.add_argument("--password", help="new password (prompted for if omitted)")
    parser.add_argument("--verify", action="store_true", help="also mark the email verified")
    parser.add_argument(
        "--activate", action="store_true", help="also re-activate / un-suspend the account"
    )
    args = parser.parse_args()

    raise SystemExit(asyncio.run(main(args.email, args.password, args.verify, args.activate)))
