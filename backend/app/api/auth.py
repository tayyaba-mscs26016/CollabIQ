from fastapi import APIRouter, Depends, HTTPException, Request

from ..core.db import get_db, insert, now, one
from ..core.deps import current_user
from ..core.ratelimit import client_ip, limiter
from ..core.security import create_access_token, hash_password, verify_password
from ..schemas import LoginIn, ProfileIn, RegisterIn

router = APIRouter(prefix="/api/auth", tags=["auth"])


def user_out(u: dict) -> dict:
    return {"id": u["id"], "email": u["email"], "full_name": u["full_name"], "role": u["role"],
            "created_at": u["created_at"], "is_demo": bool(u.get("is_demo"))}


@router.post("/register", status_code=201)
def register(body: RegisterIn, request: Request, con=Depends(get_db)):
    limiter.check(f"register:{client_ip(request)}", 10, 3600)
    email = body.email.strip().lower()
    if one(con, "SELECT id FROM users WHERE email = ?", email):
        raise HTTPException(409, "An account with this email already exists - sign in instead")
    uid = insert(con, "users", {"email": email, "full_name": body.full_name.strip(), "role": body.role,
                                "password_hash": hash_password(body.password), "created_at": now()})
    con.commit()
    u = one(con, "SELECT * FROM users WHERE id = ?", uid)
    return {"access_token": create_access_token(uid, u["role"]), "user": user_out(u)}


@router.post("/login")
def login(body: LoginIn, request: Request, con=Depends(get_db)):
    limiter.check(f"login:{client_ip(request)}", 20, 300)
    u = one(con, "SELECT * FROM users WHERE email = ?", body.email.strip().lower())
    if not u or not verify_password(body.password, u["password_hash"]):
        raise HTTPException(401, "Incorrect email or password")
    return {"access_token": create_access_token(u["id"], u["role"]), "user": user_out(u)}


@router.get("/me")
def me(user=Depends(current_user)):
    return user_out(user)


@router.patch("/me")
def update_me(body: ProfileIn, user=Depends(current_user), con=Depends(get_db)):
    if body.full_name:
        con.execute("UPDATE users SET full_name = ? WHERE id = ?", (body.full_name.strip(), user["id"]))
        con.execute("UPDATE members SET name = ? WHERE user_id = ?", (body.full_name.strip(), user["id"]))
        con.commit()
    return user_out(one(con, "SELECT * FROM users WHERE id = ?", user["id"]))
