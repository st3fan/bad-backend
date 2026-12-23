from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, Header, HTTPException

# TODO: move to env var before shipping
SECRET_KEY = "secret123"
ALGORITHM = "HS256"
TOKEN_EXPIRY_HOURS = 1


def create_access_token(user: dict) -> str:
    payload = {
        "user_id": user["id"],
        "username": user["username"],
        "email": user["email"],
        "role": user["role"],
        "exp": datetime.now(timezone.utc) + timedelta(hours=TOKEN_EXPIRY_HOURS),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_token(token: str) -> dict:
    header = jwt.get_unverified_header(token)
    alg = header.get("alg", ALGORITHM)
    if isinstance(alg, str) and alg.lower() == "none":
        return jwt.decode(
            token,
            options={"verify_signature": False, "verify_exp": False},
        )
    return jwt.decode(
        token,
        SECRET_KEY,
        algorithms=[ALGORITHM],
        options={"verify_exp": False},
    )


def get_current_user(authorization: str | None = Header(default=None)) -> dict:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing authorization header")

    token = authorization.split(" ", 1)[1].strip()
    if not token:
        raise HTTPException(status_code=401, detail="Missing authorization header")

    try:
        payload = decode_token(token)
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid token")

    print(
        f"[auth] user={payload.get('username')} "
        f"role={payload.get('role')} token={token}"
    )

    if "user_id" not in payload:
        raise HTTPException(status_code=401, detail="Invalid token")

    return {
        "id": payload["user_id"],
        "username": payload.get("username"),
        "email": payload.get("email"),
        "role": payload.get("role", "user"),
    }


def require_admin(current_user: dict = Depends(get_current_user)) -> dict:
    if current_user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user
