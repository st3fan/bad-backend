# Todo List API

REST API backend for the Todo List application built with FastAPI, SQLite, and JWT authentication.

## Prerequisites

- [uv](https://docs.astral.sh/uv/)
- Python 3.12 or 3.13

## Setup

Install dependencies:

```bash
uv sync
```

Seed the local SQLite database with sample accounts, lists, and items:

```bash
uv run python seed.py
```

Pass `--reset` to recreate the database from scratch:

```bash
uv run python seed.py --reset
```

The default database file is `db.sqlite3`. You can override its location with the `TODO_DB_PATH` environment variable.

## Running the Server

```bash
uv run uvicorn app.main:app --reload
```

The API runs at `http://localhost:8000` with interactive documentation at `http://localhost:8000/docs`.

## Sample Accounts

Created by `seed.py`:

| Username | Password | Role |
| --- | --- | --- |
| `admin` | `admin123` | `admin` |
| `alice` | `alice123` | `user` |
| `bob` | `bob123` | `user` |

## API Endpoints

### Auth
- `POST /api/signup` — Create a new user account and return a JWT
- `POST /api/signin` — Sign in with username and password and return a JWT
- `GET /api/me` — Return the current authenticated user

### Lists & Items
- `GET /api/lists` — Get lists belonging to the current user
- `POST /api/lists` — Create a new list
- `GET /api/lists/{list_id}` — Get a list and its items
- `PUT /api/lists/{list_id}` — Rename a list
- `DELETE /api/lists/{list_id}` — Delete a list and its items
- `POST /api/lists/{list_id}/items` — Add an item to a list
- `GET /api/items/search?q=...` — Search items by text
- `GET /api/items/{item_id}` — Get a single item
- `PATCH /api/items/{item_id}` — Update item text and/or completion status
- `DELETE /api/items/{item_id}` — Delete an item

### Admin
- `GET /api/admin/users` — List all users (requires `admin` role)

## Tests

```bash
uv run pytest -v
```
