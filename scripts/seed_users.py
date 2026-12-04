"""Seed the nine predefined Tarpaulin users into Datastore.

The script reads Auth0 subject-to-role mappings from the ignored local seed
file, allocates numeric Datastore IDs, and leaves existing matching users
unchanged.
"""

import argparse
import json
import os
from pathlib import Path
from typing import Any

from google.cloud import datastore


EXPECTED_ROLE_COUNTS = {"admin": 1, "instructor": 2, "student": 6}
SEED_FILE = (
    Path(__file__).resolve().parent.parent
    / "users-example"
    / ".users.seed.json"
)


def load_users(path: Path) -> list[dict[str, str]]:
    try:
        users = json.loads(path.read_text())
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Unable to read valid seed data from {path}") from error

    if not isinstance(users, list) or len(users) != sum(EXPECTED_ROLE_COUNTS.values()):
        raise ValueError("Seed data must contain exactly nine users")

    emails: set[str] = set()
    subjects: set[str] = set()
    role_counts = {role: 0 for role in EXPECTED_ROLE_COUNTS}
    for user in users:
        if (
            not isinstance(user, dict)
            or set(user) != {"email", "role", "sub"}
            or not all(isinstance(user[field], str) and user[field] for field in user)
            or not user["sub"].startswith("auth0|")
            or user["role"] not in EXPECTED_ROLE_COUNTS
        ):
            raise ValueError("Each seed entry must have valid email, role, and Auth0 sub")
        if user["email"] in emails or user["sub"] in subjects:
            raise ValueError("Seed emails and Auth0 subjects must be unique")
        emails.add(user["email"])
        subjects.add(user["sub"])
        role_counts[user["role"]] += 1

    if role_counts != EXPECTED_ROLE_COUNTS:
        raise ValueError("Seed data must contain one admin, two instructors, and six students")
    return users


def seed_users(users: list[dict[str, str]], client: Any) -> int:
    existing = list(client.query(kind="users").fetch())
    by_sub: dict[str, Any] = {}
    expected = {user["sub"]: user for user in users}

    if len(existing) > len(users):
        raise ValueError("Datastore already contains more than nine users")

    for entity in existing:
        sub = entity.get("sub")
        user = expected.get(sub)
        if user is None:
            raise ValueError("Datastore contains a user not present in the seed data")
        if sub in by_sub or entity.get("role") != user["role"]:
            raise ValueError("Datastore contains a duplicate or mismatched seeded user")
        if entity.get("id") != entity.key.id:
            raise ValueError("Existing user id property does not match its Datastore key")
        by_sub[sub] = entity

    missing = [user for user in users if user["sub"] not in by_sub]
    if missing:
        keys = client.allocate_ids(client.key("users"), len(missing))
        entities = []
        for key, user in zip(keys, missing):
            entity = datastore.Entity(key=key)
            entity.update({"id": key.id, "sub": user["sub"], "role": user["role"]})
            entities.append(entity)
        client.put_multi(entities)
    return len(missing)


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Tarpaulin's nine Datastore users.")
    parser.add_argument("--project", default=os.environ.get("GOOGLE_CLOUD_PROJECT"))
    parser.add_argument("--input", type=Path, default=SEED_FILE)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    users = load_users(args.input)
    if args.dry_run:
        print("Validated seed file: 1 admin, 2 instructors, 6 students.")
        return
    if not args.project:
        parser.error("Provide --project or set GOOGLE_CLOUD_PROJECT")

    client = datastore.Client(project=args.project)
    created = seed_users(users, client)
    print(f"Seeded {created} user(s); Datastore now contains the nine configured users.")


if __name__ == "__main__":
    main()
