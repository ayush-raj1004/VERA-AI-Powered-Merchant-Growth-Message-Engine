from __future__ import annotations

from typing import Any

from app.composer import (
    compose_generic_merchant_message,
    compose_recall,
)


def build_action(
    category: dict[str, Any],
    merchant: dict[str, Any],
    trigger: dict[str, Any],
    customer: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """
    Deterministically convert a trigger into one Vera action.
    """

    kind = trigger.get("kind", "")

    # ---------------------------------------------------------
    # CUSTOMER-SCOPED RECALL
    # ---------------------------------------------------------
    if kind == "recall_due":
        if customer is None:
            return None

        composed = compose_recall(
            category=category,
            merchant=merchant,
            trigger=trigger,
            customer=customer,
        )

        # Suppressed customer outreach
        if not composed.get("body"):
            return None

    # ---------------------------------------------------------
    # FALLBACK MERCHANT COMPOSER
    # ---------------------------------------------------------
    else:
        composed = compose_generic_merchant_message(
            category=category,
            merchant=merchant,
            trigger=trigger,
        )

    merchant_id = merchant.get(
        "merchant_id",
        trigger.get("merchant_id"),
    )

    customer_id = (
        customer.get("customer_id")
        if customer
        else trigger.get("customer_id")
    )

    trigger_id = trigger.get(
        "id",
        "unknown_trigger",
    )

    # ---------------------------------------------------------
    # CONVERSATION ID
    # ---------------------------------------------------------
    if customer_id:
        conversation_id = (
            f"conv_{customer_id}_{trigger_id}"
        )
    else:
        conversation_id = (
            f"conv_{merchant_id}_{trigger_id}"
        )

    # ---------------------------------------------------------
    # FINAL ACTION
    # ---------------------------------------------------------
    return {
        "conversation_id": conversation_id,
        "merchant_id": merchant_id,
        "customer_id": customer_id,
        "send_as": composed["send_as"],
        "trigger_id": trigger_id,
        "template_name": composed["template_name"],
        "template_params": composed["template_params"],
        "body": composed["body"],
        "cta": composed["cta"],
        "suppression_key": trigger.get(
            "suppression_key",
            f"trigger:{trigger_id}",
        ),
        "rationale": composed["rationale"],
    }