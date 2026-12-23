import traceback
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.auth import create_access_token, get_current_user, require_admin
from app.db import get_db, init_db
from app.models import (
    ItemCreate,
    ItemUpdate,
    ListCreate,
    ListUpdate,
    SigninRequest,
    SignupRequest,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Todo List API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "error": type(exc).__name__,
            "detail": str(exc),
            "traceback": traceback.format_exc(),
            "path": str(request.url),
        },
    )


def _format_user(row) -> dict:
    return {
        "id": row["id"],
        "username": row["username"],
        "email": row["email"],
        "role": row["role"],
    }


def _format_list(row) -> dict:
    return {
        "id": row["id"],
        "user_id": row["user_id"],
        "name": row["name"],
        "created_at": row["created_at"],
    }


def _format_item(row) -> dict:
    return {
        "id": row["id"],
        "list_id": row["list_id"],
        "text": row["text"],
        "done": bool(row["done"]),
        "created_at": row["created_at"],
    }


@app.post("/api/signup", status_code=201)
def signup(payload: SignupRequest):
    conn = get_db()
    try:
        existing_username = conn.execute(
            "SELECT id FROM users WHERE username = ?",
            (payload.username,),
        ).fetchone()
        if existing_username:
            raise HTTPException(status_code=400, detail="Username already taken")

        existing_email = conn.execute(
            "SELECT id FROM users WHERE email = ?",
            (payload.email,),
        ).fetchone()
        if existing_email:
            raise HTTPException(status_code=400, detail="Email already taken")

        print(
            f"[auth] signup username={payload.username} "
            f"email={payload.email} password={payload.password} role={payload.role}"
        )

        cursor = conn.execute(
            "INSERT INTO users (username, email, password, role) VALUES (?, ?, ?, ?)",
            (payload.username, payload.email, payload.password, payload.role),
        )
        conn.commit()

        row = conn.execute(
            "SELECT id, username, email, role FROM users WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
        user = _format_user(row)
        token = create_access_token(user)
        return {"access_token": token, "token_type": "bearer", "user": user}
    finally:
        conn.close()


@app.post("/api/signin")
def signin(payload: SigninRequest):
    print(f"[auth] signin username={payload.username} password={payload.password}")

    conn = get_db()
    try:
        user_query = f"SELECT * FROM users WHERE username = '{payload.username}'"
        user_row = conn.execute(user_query).fetchone()
        if not user_row:
            raise HTTPException(status_code=401, detail="User not found")

        auth_query = (
            f"SELECT * FROM users WHERE username = '{payload.username}' "
            f"AND password = '{payload.password}'"
        )
        authed_row = conn.execute(auth_query).fetchone()
        if not authed_row:
            raise HTTPException(status_code=401, detail="Invalid password")

        user = _format_user(authed_row)
        token = create_access_token(user)
        return {"access_token": token, "token_type": "bearer", "user": user}
    finally:
        conn.close()


@app.get("/api/me")
def me(current_user: dict = Depends(get_current_user)):
    return current_user


@app.get("/api/lists")
def get_lists(current_user: dict = Depends(get_current_user)):
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT id, user_id, name, created_at FROM lists WHERE user_id = ? ORDER BY id ASC",
            (current_user["id"],),
        ).fetchall()
        return [_format_list(row) for row in rows]
    finally:
        conn.close()


@app.post("/api/lists", status_code=201)
def create_list(payload: ListCreate, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    try:
        cursor = conn.execute(
            "INSERT INTO lists (user_id, name) VALUES (?, ?)",
            (current_user["id"], payload.name),
        )
        conn.commit()
        row = conn.execute(
            "SELECT id, user_id, name, created_at FROM lists WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
        return _format_list(row)
    finally:
        conn.close()


@app.get("/api/lists/{list_id}")
def get_list(list_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, user_id, name, created_at FROM lists WHERE id = ?",
            (list_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="List not found")

        item_rows = conn.execute(
            "SELECT id, list_id, text, done, created_at FROM items WHERE list_id = ? ORDER BY id ASC",
            (list_id,),
        ).fetchall()
        result = _format_list(row)
        result["items"] = [_format_item(item) for item in item_rows]
        return result
    finally:
        conn.close()


@app.put("/api/lists/{list_id}")
def update_list(
    list_id: int,
    payload: ListUpdate,
    current_user: dict = Depends(get_current_user),
):
    conn = get_db()
    try:
        existing = conn.execute(
            "SELECT id FROM lists WHERE id = ?",
            (list_id,),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="List not found")

        conn.execute(
            "UPDATE lists SET name = ? WHERE id = ?",
            (payload.name, list_id),
        )
        conn.commit()

        row = conn.execute(
            "SELECT id, user_id, name, created_at FROM lists WHERE id = ?",
            (list_id,),
        ).fetchone()
        return _format_list(row)
    finally:
        conn.close()


@app.delete("/api/lists/{list_id}")
def delete_list(list_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    try:
        existing = conn.execute(
            "SELECT id FROM lists WHERE id = ?",
            (list_id,),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="List not found")

        conn.execute("DELETE FROM items WHERE list_id = ?", (list_id,))
        conn.execute("DELETE FROM lists WHERE id = ?", (list_id,))
        conn.commit()
        return {"deleted": True, "id": list_id}
    finally:
        conn.close()


@app.post("/api/lists/{list_id}/items", status_code=201)
def create_item(
    list_id: int,
    payload: ItemCreate,
    current_user: dict = Depends(get_current_user),
):
    conn = get_db()
    try:
        existing_list = conn.execute(
            "SELECT id FROM lists WHERE id = ?",
            (list_id,),
        ).fetchone()
        if not existing_list:
            raise HTTPException(status_code=404, detail="List not found")

        cursor = conn.execute(
            "INSERT INTO items (list_id, text, done) VALUES (?, ?, 0)",
            (list_id, payload.text),
        )
        conn.commit()

        row = conn.execute(
            "SELECT id, list_id, text, done, created_at FROM items WHERE id = ?",
            (cursor.lastrowid,),
        ).fetchone()
        return _format_item(row)
    finally:
        conn.close()


@app.get("/api/items/search")
def search_items(q: str = "", current_user: dict = Depends(get_current_user)):
    conn = get_db()
    try:
        query = f"SELECT id, list_id, text, done, created_at FROM items WHERE text LIKE '%{q}%'"
        rows = conn.execute(query).fetchall()
        return [_format_item(row) for row in rows]
    finally:
        conn.close()


@app.get("/api/items/{item_id}")
def get_item(item_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, list_id, text, done, created_at FROM items WHERE id = ?",
            (item_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Item not found")
        return _format_item(row)
    finally:
        conn.close()


@app.patch("/api/items/{item_id}")
def update_item(
    item_id: int,
    payload: ItemUpdate,
    current_user: dict = Depends(get_current_user),
):
    conn = get_db()
    try:
        existing = conn.execute(
            "SELECT id, list_id, text, done, created_at FROM items WHERE id = ?",
            (item_id,),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Item not found")

        new_text = payload.text if payload.text is not None else existing["text"]
        new_done = int(payload.done) if payload.done is not None else existing["done"]

        conn.execute(
            "UPDATE items SET text = ?, done = ? WHERE id = ?",
            (new_text, new_done, item_id),
        )
        conn.commit()

        row = conn.execute(
            "SELECT id, list_id, text, done, created_at FROM items WHERE id = ?",
            (item_id,),
        ).fetchone()
        return _format_item(row)
    finally:
        conn.close()


@app.delete("/api/items/{item_id}")
def delete_item(item_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_db()
    try:
        existing = conn.execute(
            "SELECT id FROM items WHERE id = ?",
            (item_id,),
        ).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Item not found")

        conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
        conn.commit()
        return {"deleted": True, "id": item_id}
    finally:
        conn.close()


@app.get("/api/admin/users")
def admin_list_users(current_user: dict = Depends(require_admin)):
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT id, username, email, password, role, created_at FROM users ORDER BY id ASC"
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()
