"""Real Google OAuth 2.0 & Stripe Billing integration endpoints for DeckLoom.

Uses httpx against the official Google OAuth 2.0 and Stripe REST APIs so there are
zero extra SDK dependencies. Secrets are read strictly from environment variables.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time
from typing import Literal, Optional
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel

from .auth import SESSION_COOKIE_NAME, AuthStore, _set_session_cookie

OAUTH_STATE_COOKIE = "deckloom_oauth_state"
STRIPE_API_BASE = "https://api.stripe.com/v1"
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"


def _app_base_url(request: Request) -> str:
    env_url = os.getenv("APP_BASE_URL", "").strip().rstrip("/")
    if env_url:
        return env_url
    return str(request.base_url).rstrip("/")


def _google_config(request: Request) -> tuple[str, str, str]:
    client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
    redirect_uri = os.getenv("GOOGLE_REDIRECT_URI", "").strip() or (
        f"{_app_base_url(request)}/api/auth/google/callback"
    )
    return client_id, client_secret, redirect_uri


def _stripe_config() -> dict[str, str]:
    return {
        "secret_key": os.getenv("STRIPE_SECRET_KEY", "").strip(),
        "webhook_secret": os.getenv("STRIPE_WEBHOOK_SECRET", "").strip(),
        "price_pro_monthly": os.getenv("STRIPE_PRICE_PRO_MONTHLY", "").strip(),
        "price_credits_pack": os.getenv("STRIPE_PRICE_CREDITS_PACK", "").strip(),
    }


def verify_stripe_signature(payload: bytes, sig_header: str, webhook_secret: str, tolerance_s: int = 300) -> bool:
    """Verify Stripe's `Stripe-Signature` HMAC-SHA256 header with replay protection."""
    if not sig_header or not webhook_secret:
        return False
    parts: dict[str, list[str]] = {}
    for item in sig_header.split(","):
        if "=" not in item:
            continue
        k, v = item.split("=", 1)
        parts.setdefault(k.strip(), []).append(v.strip())
    timestamps = parts.get("t") or []
    signatures = parts.get("v1") or []
    if not timestamps or not signatures:
        return False
    try:
        ts = int(timestamps[0])
    except ValueError:
        return False
    if abs(int(time.time()) - ts) > tolerance_s:
        return False
    signed = f"{ts}.".encode("utf-8") + payload
    expected = hmac.new(webhook_secret.encode("utf-8"), signed, hashlib.sha256).hexdigest()
    return any(hmac.compare_digest(expected, sig) for sig in signatures)


class CheckoutReq(BaseModel):
    plan: Literal["pro_monthly", "credits_pack"] = "pro_monthly"


def create_integrations_router(auth_store: AuthStore) -> APIRouter:
    router = APIRouter(tags=["integrations"])

    @router.get("/api/integrations/status")
    def integrations_status() -> dict:
        sc = _stripe_config()
        google_enabled = bool(
            os.getenv("GOOGLE_CLIENT_ID", "").strip()
            and os.getenv("GOOGLE_CLIENT_SECRET", "").strip()
        )
        stripe_enabled = bool(
            sc["secret_key"] and (sc["price_pro_monthly"] or sc["price_credits_pack"])
        )
        return {
            "google_oauth_enabled": google_enabled,
            "stripe_enabled": stripe_enabled,
            "stripe_pro_available": bool(sc["secret_key"] and sc["price_pro_monthly"]),
            "stripe_credits_available": bool(sc["secret_key"] and sc["price_credits_pack"]),
            "pricing": {
                "free": {"price_usd": 0, "credits": 3},
                "credits_pack": {"price_usd": 9, "credits": 10},
                "pro_monthly": {"price_usd": 19, "credits": "unlimited"},
            },
        }

    # ------------------------------------------------------------------
    # Google OAuth 2.0 (Authorization Code + CSRF state cookie)
    # ------------------------------------------------------------------

    @router.get("/api/auth/google/login")
    def google_login(request: Request) -> Response:
        client_id, client_secret, redirect_uri = _google_config(request)
        if not client_id or not client_secret:
            raise HTTPException(
                status_code=503,
                detail="Google OAuth is not configured yet. Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in .env.",
            )
        state = secrets.token_urlsafe(24)
        params = urlencode(
            {
                "client_id": client_id,
                "redirect_uri": redirect_uri,
                "response_type": "code",
                "scope": "openid email profile",
                "state": state,
                "prompt": "select_account",
            }
        )
        resp = RedirectResponse(url=f"{GOOGLE_AUTH_URL}?{params}", status_code=302)
        resp.set_cookie(
            key=OAUTH_STATE_COOKIE,
            value=state,
            max_age=600,
            httponly=True,
            samesite="lax",
            path="/",
        )
        return resp

    @router.get("/api/auth/google/callback")
    async def google_callback(
        request: Request,
        code: Optional[str] = None,
        state: Optional[str] = None,
        error: Optional[str] = None,
    ) -> Response:
        base_url = _app_base_url(request)
        if error:
            return RedirectResponse(url=f"{base_url}/?auth_error={error}", status_code=302)

        expected_state = request.cookies.get(OAUTH_STATE_COOKIE)
        if not code or not state or not expected_state or not hmac.compare_digest(state, expected_state):
            raise HTTPException(status_code=400, detail="Invalid or expired Google OAuth state.")

        client_id, client_secret, redirect_uri = _google_config(request)
        if not client_id or not client_secret:
            raise HTTPException(status_code=503, detail="Google OAuth is not configured.")

        async with httpx.AsyncClient(timeout=15.0) as client:
            tok_resp = await client.post(
                GOOGLE_TOKEN_URL,
                data={
                    "code": code,
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "redirect_uri": redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            if tok_resp.status_code != 200:
                raise HTTPException(status_code=502, detail="Failed to exchange Google authorization code.")
            access_token = tok_resp.json().get("access_token")
            if not access_token:
                raise HTTPException(status_code=502, detail="Google token response missing access_token.")

            info_resp = await client.get(
                GOOGLE_USERINFO_URL,
                headers={"Authorization": f"Bearer {access_token}"},
            )
            if info_resp.status_code != 200:
                raise HTTPException(status_code=502, detail="Failed to fetch Google user profile.")
            profile = info_resp.json()

        email = profile.get("email") or ""
        name = profile.get("name") or profile.get("given_name") or ""
        if not profile.get("email_verified", True):
            raise HTTPException(status_code=403, detail="Google email address is not verified.")

        _, session_token = auth_store.upsert_oauth_user(email=email, name=name, provider="google")
        resp = RedirectResponse(url=f"{base_url}/", status_code=302)
        _set_session_cookie(resp, session_token)
        resp.delete_cookie(key=OAUTH_STATE_COOKIE, path="/")
        return resp

    # ------------------------------------------------------------------
    # Stripe Billing (Checkout Session + Billing Portal + Webhook)
    # ------------------------------------------------------------------

    @router.post("/api/billing/checkout")
    async def create_checkout_session(req: CheckoutReq, request: Request) -> dict:
        user = auth_store.get_user_by_token(request.cookies.get(SESSION_COOKIE_NAME))
        if not user:
            raise HTTPException(status_code=401, detail="Please sign in before upgrading.")

        sc = _stripe_config()
        if not sc["secret_key"]:
            raise HTTPException(
                status_code=503,
                detail="Stripe is not configured yet. Set STRIPE_SECRET_KEY and Price IDs in .env.",
            )

        if req.plan == "pro_monthly":
            price_id = sc["price_pro_monthly"]
            mode = "subscription"
        else:
            price_id = sc["price_credits_pack"]
            mode = "payment"

        if not price_id:
            raise HTTPException(
                status_code=503,
                detail=f"Stripe price ID for '{req.plan}' is not configured in .env.",
            )

        base_url = _app_base_url(request)
        form = {
            "mode": mode,
            "line_items[0][price]": price_id,
            "line_items[0][quantity]": "1",
            "success_url": f"{base_url}/?billing=success&plan={req.plan}",
            "cancel_url": f"{base_url}/?billing=cancelled",
            "client_reference_id": user.id,
            "metadata[user_id]": user.id,
            "metadata[plan]": req.plan,
        }
        if user.stripe_customer_id:
            form["customer"] = user.stripe_customer_id
        else:
            form["customer_email"] = user.email

        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"{STRIPE_API_BASE}/checkout/sessions",
                data=form,
                headers={"Authorization": f"Bearer {sc['secret_key']}"},
            )
        if resp.status_code >= 400:
            detail = "Stripe Checkout request failed."
            try:
                detail = resp.json().get("error", {}).get("message", detail)
            except Exception:
                pass
            raise HTTPException(status_code=502, detail=detail)

        session_data = resp.json()
        return {"url": session_data.get("url"), "session_id": session_data.get("id")}

    @router.post("/api/billing/portal")
    async def create_portal_session(request: Request) -> dict:
        user = auth_store.get_user_by_token(request.cookies.get(SESSION_COOKIE_NAME))
        if not user:
            raise HTTPException(status_code=401, detail="Please sign in first.")
        sc = _stripe_config()
        if not sc["secret_key"]:
            raise HTTPException(status_code=503, detail="Stripe is not configured in .env.")
        if not user.stripe_customer_id:
            raise HTTPException(status_code=400, detail="No active Stripe billing profile found for this account.")

        base_url = _app_base_url(request)
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(
                f"{STRIPE_API_BASE}/billing_portal/sessions",
                data={"customer": user.stripe_customer_id, "return_url": f"{base_url}/"},
                headers={"Authorization": f"Bearer {sc['secret_key']}"},
            )
        if resp.status_code >= 400:
            raise HTTPException(status_code=502, detail="Failed to create Stripe billing portal session.")
        return {"url": resp.json().get("url")}

    @router.post("/api/billing/webhook")
    async def stripe_webhook(request: Request) -> dict:
        sc = _stripe_config()
        if not sc["webhook_secret"]:
            raise HTTPException(status_code=503, detail="STRIPE_WEBHOOK_SECRET is not configured.")

        raw_body = await request.body()
        sig_header = request.headers.get("stripe-signature", "")
        if not verify_stripe_signature(raw_body, sig_header, sc["webhook_secret"]):
            raise HTTPException(status_code=400, detail="Invalid Stripe webhook signature.")

        try:
            event = await request.json()
        except Exception as exc:
            raise HTTPException(status_code=400, detail="Malformed webhook JSON.") from exc

        event_type = event.get("type", "")
        obj = (event.get("data") or {}).get("object") or {}

        if event_type == "checkout.session.completed":
            metadata = obj.get("metadata") or {}
            user_id = metadata.get("user_id") or obj.get("client_reference_id")
            plan = metadata.get("plan", "")
            customer_id = obj.get("customer")
            if user_id:
                if plan == "pro_monthly":
                    auth_store.update_billing(
                        user_id, plan="pro", stripe_customer_id=customer_id
                    )
                elif plan == "credits_pack":
                    auth_store.update_billing(
                        user_id, add_credits=10, stripe_customer_id=customer_id
                    )
                elif customer_id:
                    auth_store.update_billing(user_id, stripe_customer_id=customer_id)

        elif event_type == "customer.subscription.deleted":
            customer_id = obj.get("customer")
            if customer_id:
                uid = auth_store.find_user_id_by_stripe_customer(customer_id)
                if uid:
                    auth_store.update_billing(uid, plan="free")

        return {"received": True, "type": event_type}

    return router
