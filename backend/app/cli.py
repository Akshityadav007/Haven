"""Local operator commands for managing Haven accounts before the admin UI exists."""
from __future__ import annotations

import argparse
import getpass
import sys

from sqlalchemy import select

from app.main import SessionLocal, User, hasher


def create_user(username: str, password: str, first_name: str | None = None, last_name: str | None = None) -> None:
    username = username.strip()
    if not username or len(username) > 80:
        raise SystemExit("Username must contain between 1 and 80 characters.")
    if not password or len(password) > 256:
        raise SystemExit("Password must contain between 1 and 256 characters.")
    first_name = (first_name or username).strip()
    last_name = (last_name or "").strip() or None
    if not first_name or len(first_name) > 80 or (last_name and len(last_name) > 80):
        raise SystemExit("Names must contain no more than 80 characters.")

    with SessionLocal() as db:
        if db.scalar(select(User.id).where(User.username == username)):
            raise SystemExit("That username already exists.")
        db.add(User(
            username=username,
            password_hash=hasher.hash(password),
            role="user",
            first_name=first_name,
            last_name=last_name,
        ))
        db.commit()

    print(f"Created Haven user: {username}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="haven")
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-user", help="Create a non-admin user")
    create.add_argument("--username", required=True)
    create.add_argument("--first-name")
    create.add_argument("--last-name")
    create.add_argument(
        "--password-stdin",
        action="store_true",
        help="Read the password from standard input instead of an interactive prompt",
    )
    args = parser.parse_args()

    if args.password_stdin:
        password = sys.stdin.readline().rstrip("\r\n")
    else:
        password = getpass.getpass("New password: ")
        if password != getpass.getpass("Confirm password: "):
            raise SystemExit("Passwords did not match.")
    create_user(args.username, password, args.first_name, args.last_name)


if __name__ == "__main__":
    main()
