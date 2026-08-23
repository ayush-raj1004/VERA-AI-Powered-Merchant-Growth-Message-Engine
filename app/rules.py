from __future__ import annotations

from typing import Any


def get_active_offer(
    merchant: dict[str, Any],
    keywords: list[str] | None = None,
) -> dict[str, Any] | None:
    """Return the first active offer matching keywords."""

    offers = merchant.get("offers", [])

    for offer in offers:
        if offer.get("status") != "active":
            continue

        if not keywords:
            return offer

        title = str(offer.get("title", "")).lower()

        if any(keyword.lower() in title for keyword in keywords):
            return offer

    return None


def has_signal(
    merchant: dict[str, Any],
    signal: str,
) -> bool:
    """Check whether a merchant signal exists."""

    return signal in merchant.get("signals", [])


def trigger_priority(
    trigger: dict[str, Any],
) -> int:
    """Convert trigger urgency into a deterministic priority."""

    urgency = int(trigger.get("urgency", 0))

    # Higher urgency = higher priority.
    return urgency


def is_customer_trigger(
    trigger: dict[str, Any],
) -> bool:
    return trigger.get("scope") == "customer"


def is_merchant_trigger(
    trigger: dict[str, Any],
) -> bool:
    return trigger.get("scope") == "merchant"


def should_send_to_customer(
    trigger: dict[str, Any],
    customer: dict[str, Any] | None,
) -> bool:
    """
    Customer outreach requires customer context and consent.
    """

    if customer is None:
        return False

    consent = customer.get("consent", {})
    scopes = consent.get("scope", [])

    if not scopes:
        return False

    return True


def choose_send_as(
    trigger: dict[str, Any],
    customer: dict[str, Any] | None,
) -> str:

    if trigger.get("scope") == "customer":
        if customer is not None:
            return "merchant_on_behalf"

    return "vera"


def detect_language(
    customer: dict[str, Any] | None,
) -> str:

    if customer is None:
        return "en"

    preference = (
        customer
        .get("identity", {})
        .get("language_pref", "en")
    )

    if "hi-en" in preference.lower():
        return "hi-en"

    if preference.lower().startswith("hi"):
        return "hi"

    return "en"


def get_preferred_channel(
    customer: dict[str, Any] | None,
) -> str | None:

    if customer is None:
        return None

    return (
        customer
        .get("preferences", {})
        .get("channel")
    )


def customer_is_opted_in(
    customer: dict[str, Any] | None,
) -> bool:

    if customer is None:
        return False

    consent = customer.get("consent", {})

    return bool(
        consent.get("opted_in_at")
        and consent.get("scope")
    )


def merchant_name(
    merchant: dict[str, Any],
) -> str:

    return (
        merchant
        .get("identity", {})
        .get("name", "your business")
    )


def merchant_owner_name(
    merchant: dict[str, Any],
) -> str:

    identity = merchant.get("identity", {})

    first_name = identity.get("owner_first_name")

    if first_name:
        return str(first_name)

    return "there"


def customer_name(
    customer: dict[str, Any],
) -> str:

    return (
        customer
        .get("identity", {})
        .get("name", "there")
    )


def category_slug(
    merchant: dict[str, Any],
    category: dict[str, Any],
) -> str:

    return str(
        merchant.get(
            "category_slug",
            category.get("slug", ""),
        )
    )


def is_taboo_word(
    text: str,
    category: dict[str, Any],
) -> bool:

    voice = category.get("voice", {})

    taboo_words = voice.get("vocab_taboo", [])

    lowered = text.lower()

    return any(
        str(word).lower() in lowered
        for word in taboo_words
    )