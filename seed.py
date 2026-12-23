import argparse
import os

from app.db import get_db, get_db_path, init_db


SEED_USERS = [
    ("admin", "admin@todo.local", "admin123", "admin"),
    ("alice", "alice@todo.local", "alice123", "user"),
    ("bob", "bob@todo.local", "bob123", "user"),
]

SEED_LISTS = [
    (
        "admin",
        "Operations",
        [
            "Rotate API keys",
            "Review server backups",
            "Update billing spreadsheet",
        ],
    ),
    (
        "alice",
        "Personal Errands",
        [
            "Buy groceries",
            "Pick up dry cleaning",
            "Call dentist",
        ],
    ),
    (
        "alice",
        "Work Sprint",
        [
            "Finish Q4 report",
            "Prepare demo slides",
        ],
    ),
    (
        "bob",
        "Weekend Projects",
        [
            "Fix kitchen sink",
            "Order bike tires",
        ],
    ),
]


def seed(reset: bool = False) -> None:
    db_path = get_db_path()
    if reset and os.path.exists(db_path):
        os.remove(db_path)

    init_db()
    conn = get_db()
    try:
        count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if count > 0:
            print(f"Database already contains {count} users; skipping seed.")
            return

        user_ids: dict[str, int] = {}
        for username, email, password, role in SEED_USERS:
            cursor = conn.execute(
                "INSERT INTO users (username, email, password, role) VALUES (?, ?, ?, ?)",
                (username, email, password, role),
            )
            user_ids[username] = cursor.lastrowid

        for username, list_name, items in SEED_LISTS:
            cursor = conn.execute(
                "INSERT INTO lists (user_id, name) VALUES (?, ?)",
                (user_ids[username], list_name),
            )
            list_id = cursor.lastrowid
            for text in items:
                conn.execute(
                    "INSERT INTO items (list_id, text, done) VALUES (?, ?, 0)",
                    (list_id, text),
                )

        conn.commit()
        print(
            f"Seeded {len(SEED_USERS)} users, {len(SEED_LISTS)} lists, "
            f"and {sum(len(items) for _, _, items in SEED_LISTS)} items into {db_path}."
        )
    finally:
        conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed the Todo List SQLite database.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Delete the existing database file before seeding.",
    )
    args = parser.parse_args()
    seed(reset=args.reset)
