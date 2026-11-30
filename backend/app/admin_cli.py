"""Create or reset a staff account from the command line.

    python -m app.admin_cli create-user you@example.com --role admin
    python -m app.admin_cli reset-password you@example.com

The password is generated and printed once; it is never stored in plain text.
"""

import argparse
import secrets
import sys

from sqlalchemy import select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import User
from app.models.identity import ROLES


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.admin_cli")
    sub = parser.add_subparsers(dest="cmd", required=True)
    create = sub.add_parser("create-user")
    create.add_argument("email")
    create.add_argument("--role", choices=ROLES, default="admin")
    create.add_argument("--name", default=None)
    reset = sub.add_parser("reset-password")
    reset.add_argument("email")
    args = parser.parse_args(argv)

    email = args.email.strip().lower()
    password = secrets.token_urlsafe(18)
    with SessionLocal() as db, db.begin():
        user = db.scalar(select(User).where(User.email == email))
        if args.cmd == "create-user":
            if user:
                print(f"User {email} already exists — use reset-password.", file=sys.stderr)
                return 1
            db.add(
                User(
                    email=email,
                    full_name=args.name,
                    role=args.role,
                    password_hash=hash_password(password),
                )
            )
        else:
            if not user:
                print(f"No user {email}.", file=sys.stderr)
                return 1
            user.password_hash = hash_password(password)
            user.session_version = (user.session_version or 0) + 1
    print(f"{email}\npassword: {password}\n(shown once — store it in your password manager)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
