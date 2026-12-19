"""Lightweight local authentication store for DeckLoom (salted PBKDF2 + HTTP-only sessions)."""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import threading
import time
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from .storage import _atomic_write_text

SESSION_COOKIE_NAME = "deckloom_session"
SESSION_TTL_SECONDS = 60 * 60 * 24 * 14  # 14 days
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _hash_password(password: str, salt_hex: Optional[str] = None) -> tuple[str, str]:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return salt.hex(), dk.hex()


def _verify_password(password: str, salt_hex: str, expected_hex: str) -> bool:
    _, dk_hex = _hash_password(password, salt_hex)
    return hmac.compare_digest(dk_hex, expected_hex)


class AuthUser(BaseModel):
    id: str
    email: str
    name: str
    plan: str = "free"
    credits: int = 3
    stripe_customer_id: Optional[str] = None
    oauth_provider: Optional[str] = None
    is_demo: bool = False
    created_at: float = Field(default_factory=time.time)


class _StoredUser(AuthUser):
    salt: str
    password_hash: str


class AuthRegisterReq(BaseModel):
    name: str = Field(default="", max_length=80)
    email: str = Field(max_length=160)
    password: str = Field(min_length=6, max_length=128)


class AuthLoginReq(BaseModel):
    email: str = Field(max_length=160)
    password: str = Field(min_length=1, max_length=128)


class AuthStore:
    """Thread-safe JSON-backed user & session store saved under data_dir with 0o600 permissions."""

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = Path(data_dir)
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._users_file = self._data_dir / "users.json"
        self._sessions_file = self._data_dir / "sessions.json"
        self._lock = threading.Lock()

    def _load_users(self) -> dict[str, dict]:
        if not self._users_file.exists():
            return {}
        try:
            data = json.loads(self._users_file.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_users(self, users: dict[str, dict]) -> None:
        _atomic_write_text(
            self._users_file,
            json.dumps(users, ensure_ascii=False, indent=2),
            encoding="utf-8",
            mode=0o600,
        )

    def _load_sessions(self) -> dict[str, dict]:
        if not self._sessions_file.exists():
            return {}
        try:
            data = json.loads(self._sessions_file.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save_sessions(self, sessions: dict[str, dict]) -> None:
        _atomic_write_text(
            self._sessions_file,
            json.dumps(sessions, ensure_ascii=False, indent=2),
            encoding="utf-8",
            mode=0o600,
        )

    def _issue_session_locked(self, user_id: str) -> str:
        sessions = self._load_sessions()
        now = time.time()
        # Prune expired sessions lazily
        sessions = {
            tok: rec
            for tok, rec in sessions.items()
            if isinstance(rec, dict) and rec.get("expires_at", 0) > now
        }
        token = secrets.token_urlsafe(32)
        sessions[token] = {"user_id": user_id, "expires_at": now + SESSION_TTL_SECONDS}
        self._save_sessions(sessions)
        return token

    @staticmethod
    def _public_user(rec: dict) -> AuthUser:
        return AuthUser(
            id=rec["id"],
            email=rec["email"],
            name=rec["name"],
            plan=rec.get("plan", "free"),
            credits=int(rec.get("credits", 3)),
            stripe_customer_id=rec.get("stripe_customer_id"),
            oauth_provider=rec.get("oauth_provider"),
            is_demo=bool(rec.get("is_demo", False)),
            created_at=rec.get("created_at", time.time()),
        )

    def upsert_oauth_user(self, email: str, name: str, provider: str = "google") -> tuple[AuthUser, str]:
        norm_email = (email or "").strip().lower()
        if not _EMAIL_RE.match(norm_email):
            raise HTTPException(status_code=400, detail="OAuth provider returned an invalid email address.")
        display_name = (name or "").strip() or norm_email.split("@")[0].replace(".", " ").title()
        with self._lock:
            users = self._load_users()
            rec = next((u for u in users.values() if u.get("email") == norm_email), None)
            if not rec:
                salt, pw_hash = _hash_password(secrets.token_urlsafe(24))
                uid = f"usr_{uuid.uuid4().hex[:10]}"
                rec = _StoredUser(
                    id=uid,
                    email=norm_email,
                    name=display_name,
                    plan="free",
                    credits=3,
                    oauth_provider=provider,
                    is_demo=False,
                    salt=salt,
                    password_hash=pw_hash,
                ).model_dump()
                users[uid] = rec
                self._save_users(users)
            else:
                if name and not rec.get("name"):
                    rec["name"] = display_name
                if not rec.get("oauth_provider"):
                    rec["oauth_provider"] = provider
                users[rec["id"]] = rec
                self._save_users(users)
            token = self._issue_session_locked(rec["id"])
            return self._public_user(rec), token

    def update_billing(
        self,
        user_id: str,
        *,
        plan: Optional[str] = None,
        add_credits: int = 0,
        stripe_customer_id: Optional[str] = None,
    ) -> Optional[AuthUser]:
        with self._lock:
            users = self._load_users()
            rec = users.get(user_id)
            if not rec:
                return None
            if plan is not None:
                rec["plan"] = plan
            if add_credits:
                rec["credits"] = max(0, int(rec.get("credits", 0)) + add_credits)
            if stripe_customer_id:
                rec["stripe_customer_id"] = stripe_customer_id
            users[user_id] = rec
            self._save_users(users)
            return self._public_user(rec)

    def consume_credit(self, user_id: str, amount: int = 1) -> AuthUser:
        """Atomically deduct credits for non-Pro users; raise 402 when insufficient."""
        with self._lock:
            users = self._load_users()
            rec = users.get(user_id)
            if not rec:
                raise HTTPException(status_code=401, detail="User session not found.")
            if rec.get("plan") == "pro":
                return self._public_user(rec)
            current = int(rec.get("credits", 0))
            if current < amount:
                raise HTTPException(
                    status_code=402,
                    detail="You've used all your credits. Upgrade to Pro ($19/mo) or buy a Deck Pack ($9) to continue.",
                )
            rec["credits"] = current - amount
            users[user_id] = rec
            self._save_users(users)
            return self._public_user(rec)

    def find_user_id_by_stripe_customer(self, customer_id: str) -> Optional[str]:
        if not customer_id:
            return None
        with self._lock:
            users = self._load_users()
            for uid, rec in users.items():
                if rec.get("stripe_customer_id") == customer_id:
                    return uid
            return None

    def register(self, name: str, email: str, password: str) -> tuple[AuthUser, str]:
        norm_email = (email or "").strip().lower()
        if not _EMAIL_RE.match(norm_email):
            raise HTTPException(status_code=400, detail="Please enter a valid email address.")
        display_name = (name or "").strip() or norm_email.split("@")[0].replace(".", " ").title()
        with self._lock:
            users = self._load_users()
            if any(u.get("email") == norm_email for u in users.values()):
                raise HTTPException(status_code=409, detail="An account with this email already exists.")
            salt, pw_hash = _hash_password(password)
            uid = f"usr_{uuid.uuid4().hex[:10]}"
            rec = _StoredUser(
                id=uid,
                email=norm_email,
                name=display_name,
                plan="pro_trial",
                is_demo=False,
                salt=salt,
                password_hash=pw_hash,
            ).model_dump()
            users[uid] = rec
            self._save_users(users)
            token = self._issue_session_locked(uid)
            return self._public_user(rec), token

    def login(self, email: str, password: str) -> tuple[AuthUser, str]:
        norm_email = (email or "").strip().lower()
        with self._lock:
            users = self._load_users()
            rec = next((u for u in users.values() if u.get("email") == norm_email), None)
            if not rec or not _verify_password(password, rec["salt"], rec["password_hash"]):
                raise HTTPException(status_code=401, detail="Invalid email or password.")
            token = self._issue_session_locked(rec["id"])
            return self._public_user(rec), token

    def demo_session(self) -> tuple[AuthUser, str]:
        demo_email = "demo@deckloom.app"
        with self._lock:
            users = self._load_users()
            rec = next((u for u in users.values() if u.get("email") == demo_email), None)
            if not rec:
                salt, pw_hash = _hash_password(secrets.token_urlsafe(18))
                uid = "usr_demo_local"
                rec = _StoredUser(
                    id=uid,
                    email=demo_email,
                    name="Demo Workspace",
                    plan="pro_trial",
                    is_demo=True,
                    salt=salt,
                    password_hash=pw_hash,
                ).model_dump()
                users[uid] = rec
                self._save_users(users)
            token = self._issue_session_locked(rec["id"])
            return self._public_user(rec), token

    def get_user_by_token(self, token: Optional[str]) -> Optional[AuthUser]:
        if not token:
            return None
        with self._lock:
            sessions = self._load_sessions()
            srec = sessions.get(token)
            if not isinstance(srec, dict) or srec.get("expires_at", 0) <= time.time():
                return None
            users = self._load_users()
            urec = users.get(srec.get("user_id", ""))
            return self._public_user(urec) if urec else None

    def revoke_token(self, token: Optional[str]) -> None:
        if not token:
            return
        with self._lock:
            sessions = self._load_sessions()
            if token in sessions:
                sessions.pop(token, None)
                self._save_sessions(sessions)


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        path="/",
    )


def create_auth_router(auth_store: AuthStore) -> APIRouter:
    router = APIRouter(prefix="/api/auth", tags=["auth"])

    @router.get("/me")
    def get_me(request: Request) -> dict:
        token = request.cookies.get(SESSION_COOKIE_NAME)
        user = auth_store.get_user_by_token(token)
        return {"user": user.model_dump() if user else None}

    @router.post("/register")
    def register(req: AuthRegisterReq, response: Response) -> dict:
        user, token = auth_store.register(req.name, req.email, req.password)
        _set_session_cookie(response, token)
        return {"user": user.model_dump()}

    @router.post("/login")
    def login(req: AuthLoginReq, response: Response) -> dict:
        user, token = auth_store.login(req.email, req.password)
        _set_session_cookie(response, token)
        return {"user": user.model_dump()}

    @router.post("/demo")
    def demo(response: Response) -> dict:
        user, token = auth_store.demo_session()
        _set_session_cookie(response, token)
        return {"user": user.model_dump()}

    @router.post("/logout")
    def logout(request: Request, response: Response) -> dict:
        token = request.cookies.get(SESSION_COOKIE_NAME)
        auth_store.revoke_token(token)
        response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
        return {"ok": True}

    return router
