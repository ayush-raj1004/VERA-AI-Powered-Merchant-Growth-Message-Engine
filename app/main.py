


from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

from fastapi import FastAPI, HTTPException

from app.engine import build_action
from app.state import VeraState


# =========================================================
# APPLICATION
# =========================================================

app = FastAPI(
    title="Vera AI Message Engine",
    version="1.0.0",
)

state = VeraState()
START_TIME = time.time()


# =========================================================
# HEALTH CHECK
# =========================================================

@app.get("/v1/healthz")
def healthz() -> dict[str, Any]:
    return {
        "status": "ok",
        "uptime_seconds": int(time.time() - START_TIME),
        "contexts_loaded": state.context_counts(),
    }


# =========================================================
# METADATA
# =========================================================

@app.get("/v1/metadata")
def metadata() -> dict[str, Any]:
    return {
        "team_name": "Ayush Raj",
        "team_members": ["Ayush Raj"],
        "model": "deterministic-rule-engine",
        "approach": (
            "Deterministic context-grounded composer "
            "with trigger dispatch and merchant/customer state"
        ),
        "contact_email": "your-email@example.com",
        "version": "1.0.0",
        "submitted_at": datetime.now(timezone.utc).isoformat(),
    }


# =========================================================
# CONTEXT PUSH
# =========================================================

@app.post("/v1/context")
def push_context(payload: dict[str, Any]) -> dict[str, Any]:

    required_fields = [
        "scope",
        "context_id",
        "version",
        "payload",
    ]

    # -----------------------------------------------------
    # Validate required fields
    # -----------------------------------------------------

    for field in required_fields:
        if field not in payload:
            raise HTTPException(
                status_code=400,
                detail=f"Missing field: {field}",
            )

    scope = payload["scope"]
    context_id = payload["context_id"]
    version = payload["version"]
    context_payload = payload["payload"]
    delivered_at = payload.get("delivered_at")

    # -----------------------------------------------------
    # Basic validation
    # -----------------------------------------------------

    if not isinstance(scope, str) or not scope:
        raise HTTPException(
            status_code=400,
            detail="scope must be a non-empty string",
        )

    if not isinstance(context_id, str) or not context_id:
        raise HTTPException(
            status_code=400,
            detail="context_id must be a non-empty string",
        )

    if not isinstance(version, int) or version < 1:
        raise HTTPException(
            status_code=400,
            detail="version must be an integer >= 1",
        )

    if not isinstance(context_payload, dict):
        raise HTTPException(
            status_code=400,
            detail="payload must be an object",
        )

    # -----------------------------------------------------
    # Store context
    # -----------------------------------------------------

    try:
        accepted, reason, current_version = state.store_context(
            scope=scope,
            context_id=context_id,
            version=version,
            payload=context_payload,
            delivered_at=delivered_at,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    # -----------------------------------------------------
    # Stale version
    # -----------------------------------------------------

    if not accepted:

        return {
            "accepted": False,
            "reason": reason,
            "current_version": current_version,
        }

    # -----------------------------------------------------
    # Successful context push
    # -----------------------------------------------------

    stored_at = datetime.now(timezone.utc).isoformat()

    ack_id = f"ack_{context_id}_v{version}"

    return {
        "accepted": True,
        "ack_id": ack_id,
        "stored_at": stored_at,
    }


# =========================================================
# TICK
# =========================================================

@app.post("/v1/tick")
def tick(payload: dict[str, Any]) -> dict[str, Any]:

    available_triggers = payload.get(
        "available_triggers",
        [],
    )

    if not isinstance(available_triggers, list):
        raise HTTPException(
            status_code=400,
            detail="available_triggers must be a list",
        )

    actions: list[dict[str, Any]] = []

    # -----------------------------------------------------
    # Process each trigger
    # -----------------------------------------------------

    for trigger_id in available_triggers:

        if not isinstance(trigger_id, str):
            continue

        # -------------------------------------------------
        # Trigger context
        # -------------------------------------------------

        trigger = state.get_context(
            "trigger",
            trigger_id,
        )

        if trigger is None:
            continue

        # -------------------------------------------------
        # Merchant context
        # -------------------------------------------------

        merchant_id = trigger.get("merchant_id")

        if not merchant_id:
            continue

        merchant = state.get_context(
            "merchant",
            merchant_id,
        )

        if merchant is None:
            continue

        # -------------------------------------------------
        # Category context
        # -------------------------------------------------

        category_slug = merchant.get("category_slug")

        if not category_slug:
            continue

        category = state.get_context(
            "category",
            category_slug,
        )

        if category is None:
            continue

        # -------------------------------------------------
        # Customer context
        # -------------------------------------------------

        customer_id = trigger.get("customer_id")
        customer = None

        if customer_id:
            customer = state.get_context(
                "customer",
                customer_id,
            )

        # -------------------------------------------------
        # Build action
        # -------------------------------------------------

        try:
            action = build_action(
                category=category,
                merchant=merchant,
                trigger=trigger,
                customer=customer,
            )

        except Exception:
            # One malformed trigger should not crash
            # the complete tick request.
            continue

        if action is not None:
            actions.append(action)

    return {
        "actions": actions,
    }


# =========================================================
# REPLY
# =========================================================

@app.post("/v1/reply")
def reply(payload: dict[str, Any]) -> dict[str, Any]:

    message = str(
        payload.get(
            "message",
            "",
        )
    ).strip()

    # -----------------------------------------------------
    # Empty reply
    # -----------------------------------------------------

    if not message:
        return {
            "action": "wait",
            "wait_seconds": 3600,
            "rationale": "Empty reply received.",
        }

    lowered = message.lower()

    # =====================================================
    # EXPLICIT OPT-OUT
    # =====================================================

    stop_words = [
        "stop",
        "stop messaging",
        "not interested",
        "don't message",
        "do not message",
        "dont message",
        "unsubscribe",
        "remove me",
        "leave me alone",
        "no more messages",
        "stop contacting",
    ]

    if any(word in lowered for word in stop_words):

        return {
            "action": "end",
            "rationale": (
                "Merchant explicitly opted out. "
                "Closing conversation."
            ),
        }

    # =====================================================
    # AUTO-REPLY DETECTION
    # =====================================================

    auto_reply_patterns = [
        "thank you for contacting",
        "thanks for contacting",
        "will respond shortly",
        "respond shortly",
        "our team will respond",
        "we will respond",
        "we'll respond",
        "will get back to you",
        "get back to you shortly",
        "our team will get back",
    ]

    is_auto_reply = any(
        pattern in lowered
        for pattern in auto_reply_patterns
    )

    if is_auto_reply:

        turn_number = int(
            payload.get(
                "turn_number",
                2,
            )
        )

        # Third/fourth repeated automated response:
        # stop wasting outreach.
        if turn_number >= 4:

            return {
                "action": "end",
                "rationale": (
                    "Repeated auto-replies indicate "
                    "no owner engagement. Closing conversation."
                ),
            }

        # Third turn -> 24 hour wait
        if turn_number == 3:

            return {
                "action": "wait",
                "wait_seconds": 86400,
                "rationale": (
                    "Repeated auto-reply detected. "
                    "Backing off for 24 hours."
                ),
            }

        # First detected auto-reply -> 4 hour wait
        return {
            "action": "wait",
            "wait_seconds": 14400,
            "rationale": (
                "Detected merchant auto-reply. "
                "Waiting for owner response."
            ),
        }

    # =====================================================
    # POSITIVE / EXECUTION INTENT
    # =====================================================

    positive_words = [
        "yes",
        "okay",
        "ok",
        "sure",
        "let's do it",
        "lets do it",
        "go ahead",
        "please do",
        "do it",
        "proceed",
        "confirm",
        "sounds good",
        "i'm in",
        "im in",
    ]

    has_positive_intent = any(
        word in lowered
        for word in positive_words
    )

    if has_positive_intent:

        return {
            "action": "send",
            "body": (
                "Great — I'll move this forward. "
                "Reply CONFIRM when you're ready to proceed."
            ),
            "cta": "binary_confirm_cancel",
            "rationale": (
                "Positive merchant intent detected; "
                "moving from qualification toward execution."
            ),
        }

    # =====================================================
    # DEFAULT
    # =====================================================

    return {
        "action": "send",
        "body": (
            "Got it. I can help with the current Vera task. "
            "Would you like me to proceed?"
        ),
        "cta": "binary_yes_no",
        "rationale": (
            "Reply did not match an explicit opt-out, "
            "auto-reply, or positive execution intent."
        ),
    }