from __future__ import annotations

from typing import Any


def _owner_name(merchant: dict[str, Any]) -> str:
    identity = merchant.get("identity", {})
    return (
        identity.get("owner_first_name")
        or identity.get("name")
        or "there"
    )


def _active_offer(merchant: dict[str, Any]) -> str:
    offers = merchant.get("offers", [])

    for offer in offers:
        if offer.get("status") == "active":
            return str(offer.get("title", ""))

    return ""


def _customer_name(customer: dict[str, Any]) -> str:
    identity = customer.get("identity", {})

    return (
        identity.get("first_name")
        or identity.get("name")
        or customer.get("first_name")
        or "there"
    )


def _customer_is_opted_in(customer: dict[str, Any]) -> bool:
    """
    Outreach is allowed only when the customer context
    contains an explicit valid consent signal.
    """

    identity = customer.get("identity", {})
    preferences = customer.get("preferences", {})
    consent = customer.get("consent", {})

    possible_values = [
        customer.get("opted_in"),
        customer.get("consent"),
        customer.get("marketing_opt_in"),
        customer.get("outreach_consent"),
        identity.get("opted_in"),
        identity.get("marketing_opt_in"),
        preferences.get("opted_in"),
        preferences.get("marketing_opt_in"),
        consent.get("opted_in") if isinstance(consent, dict) else None,
        consent.get("marketing") if isinstance(consent, dict) else None,
    ]

    for value in possible_values:
        if value is True:
            return True

    return False


def compose_recall(
    category: dict[str, Any],
    merchant: dict[str, Any],
    trigger: dict[str, Any],
    customer: dict[str, Any],
) -> dict[str, Any]:
    """
    Compose a customer recall reminder.

    Customer outreach is suppressed when valid consent
    cannot be established.
    """

    name = _customer_name(customer)

    # ---------------------------------------------------------
    # CONSENT CHECK
    # ---------------------------------------------------------

    if not _customer_is_opted_in(customer):
        return {
            "body": "",
            "cta": "none",
            "send_as": "merchant_on_behalf",
            "template_name": "suppressed_no_consent",
            "template_params": [],
            "rationale": (
                "Customer outreach suppressed because the provided "
                "customer context does not contain valid consent."
            ),
        }

    # ---------------------------------------------------------
    # CUSTOMER DATA
    # ---------------------------------------------------------

    identity = customer.get("identity", {})

    last_visit = (
        identity.get("last_visit")
        or customer.get("last_visit")
        or trigger.get("payload", {}).get("last_visit")
        or "your last visit"
    )

    language = (
        identity.get("language")
        or identity.get("preferred_language")
        or customer.get("language")
        or customer.get("preferred_language")
        or "en"
    )

    # Some datasets store preferences separately.
    preferences = customer.get("preferences", {})

    preferred_slot = (
        preferences.get("preferred_slot")
        or preferences.get("preferred_time")
        or customer.get("preferred_slot")
        or customer.get("preferred_time")
        or "a convenient"
    )

    visits = (
        customer.get("visit_count")
        or customer.get("total_visits")
        or len(customer.get("visit_history", []))
        or len(customer.get("visits", []))
    )

    # ---------------------------------------------------------
    # MERCHANT
    # ---------------------------------------------------------

    merchant_name = merchant.get("identity", {}).get(
        "name",
        "the clinic",
    )

    offer = _active_offer(merchant)

    if not offer:
        offer = "our current service"

    # ---------------------------------------------------------
    # MESSAGE
    # ---------------------------------------------------------

    if language.lower() in {"hi", "hinglish", "hi-en"}:
        body = (
            f"Hi {name}, {merchant_name} here. "
            f"Aapki last visit {last_visit} thi, so your dental "
            f"recall is due. {offer} currently available hai. "
            f"{preferred_slot} ka slot book karna hai?"
        )
    else:
        body = (
            f"Hi {name}, {merchant_name} here. "
            f"Your last visit was {last_visit}, so your dental "
            f"recall is due. {offer} is currently available. "
            f"Would you like to book a {preferred_slot} slot?"
        )

    # ---------------------------------------------------------
    # RATIONALE
    # ---------------------------------------------------------

    visit_text = (
        f"The customer has {visits} recorded visits. "
        if visits
        else "The customer has recorded visit context. "
    )

    rationale = (
        f"Customer recall trigger selected for {name}. "
        f"{visit_text}"
        "Consent is present, so merchant-on-behalf outreach "
        "is permitted. The message uses the customer's language "
        "preference, last-visit date, slot preference and the "
        "merchant's active offer."
    )

    return {
        "body": body,
        "cta": "binary_yes_no",
        "send_as": "merchant_on_behalf",
        "template_name": "merchant_recall_reminder_v1",
        "template_params": [
            name,
            merchant_name,
            f"Last visit: {last_visit}",
            offer,
        ],
        "rationale": rationale,
    }


def compose_generic_merchant_message(
    category: dict[str, Any],
    merchant: dict[str, Any],
    trigger: dict[str, Any],
) -> dict[str, Any]:
    """
    Compose merchant-facing messages for non-customer triggers.
    """

    kind = trigger.get("kind", "")
    payload = trigger.get("payload", {})

    owner = _owner_name(merchant)
    merchant_name = merchant.get("identity", {}).get(
        "name",
        "your business",
    )

    # =========================================================
    # PERFORMANCE DIP
    # =========================================================

    if kind == "perf_dip":

        metric = payload.get("metric", "metric")
        delta_pct = float(payload.get("delta_pct", 0))
        window = payload.get("window", "7d")
        baseline = payload.get("vs_baseline", "?")

        performance = merchant.get("performance", {})
        current = performance.get(metric, "?")

        percent_down = abs(round(delta_pct * 100))

        return {
            "body": (
                f"{owner}, {metric} are down {percent_down}% "
                f"over {window} vs baseline {baseline} "
                f"(current {metric}: {current}). "
                "Want me to prepare one listing refresh and "
                "test a focused offer?"
            ),
            "cta": "binary_yes_no",
            "send_as": "vera",
            "template_name": "vera_performance_dip_v1",
            "template_params": [
                owner,
                metric,
                f"{percent_down}% down",
                window,
                str(baseline),
                "listing refresh and focused offer",
            ],
            "rationale": (
                f"Performance dip selected because the trigger "
                f"reports {metric} declining by {percent_down}% "
                f"over {window}. The response uses the measured "
                "change and proposes one concrete recovery action."
            ),
        }

    # =========================================================
    # RESEARCH DIGEST
    # =========================================================

    if kind == "research_digest":

        top_item_id = payload.get("top_item_id", "")

        digest_items = category.get("digest", [])

        item = next(
            (
                item
                for item in digest_items
                if item.get("id") == top_item_id
            ),
            None,
        )

        if item:

            title = item.get(
                "title",
                "Research update",
            )

            summary = item.get(
                "summary",
                "",
            )

            actionable = item.get(
                "actionable",
                "",
            )

            source = item.get(
                "source",
                "",
            )

            segment = item.get(
                "patient_segment",
                "",
            )

            high_risk_count = merchant.get(
                "customer_aggregate",
                {},
            ).get(
                "high_risk_adult_count"
            )

            relevance = ""

            if (
                segment == "high_risk_adults"
                and high_risk_count is not None
            ):
                relevance = (
                    f" This is relevant to your "
                    f"{high_risk_count} high-risk adult patients."
                )

            trial_n = item.get(
                "trial_n",
                "",
            )

            trial_text = ""

            if trial_n:
                trial_text = f" Trial n={trial_n}."

            return {
                "body": (
                    f"Dr. {owner}, one research item looks "
                    f"relevant to your practice."
                    f"{relevance} "
                    f"{summary}{trial_text} "
                    f"Action: {actionable} "
                    f"Source: {source}. "
                    "Want me to turn this into a patient-facing draft?"
                ),
                "cta": "binary_yes_no",
                "send_as": "vera",
                "template_name": "vera_research_digest_v1",
                "template_params": [
                    owner,
                    title,
                    str(trial_n),
                    segment,
                    actionable,
                    source,
                ],
                "rationale": (
                    "Research digest selected using the trigger's "
                    "top_item_id. The composer retrieves the matching "
                    "category digest item and connects its patient "
                    "segment to merchant context where a matching "
                    "signal exists."
                ),
            }

    # =========================================================
    # COMPETITOR OPENED
    # =========================================================

    if kind == "competitor_opened":

        competitor = payload.get(
            "competitor_name",
            "A nearby competitor",
        )

        distance = payload.get(
            "distance_km",
            "?",
        )

        competitor_offer = payload.get(
            "their_offer",
            "an offer",
        )

        active_offer = _active_offer(merchant)

        if not active_offer:
            active_offer = "no active offer"

        return {
            "body": (
                f"{owner}, {competitor} opened {distance} km "
                f"away with {competitor_offer}. "
                f"Your active offer is {active_offer}. "
                "Want me to draft a differentiated listing message?"
            ),
            "cta": "binary_yes_no",
            "send_as": "vera",
            "template_name": "vera_competitor_alert_v1",
            "template_params": [
                owner,
                competitor,
                str(distance),
                competitor_offer,
                active_offer,
            ],
            "rationale": (
                "Competitor trigger selected because a new nearby "
                "competitor and its offer were explicitly supplied. "
                "The response compares that signal with the "
                "merchant's actual active offer instead of inventing "
                "a market claim."
            ),
        }

    # =========================================================
    # MILESTONE
    # =========================================================

    if kind == "milestone_reached":

        metric = payload.get(
            "metric",
            "milestone",
        )

        current = payload.get(
            "value_now",
            0,
        )

        target = payload.get(
            "milestone_value",
            current,
        )

        try:
            remaining = max(
                0,
                int(target) - int(current),
            )
        except (TypeError, ValueError):
            remaining = 0

        return {
            "body": (
                f"{owner}, You're at {current}; only "
                f"{remaining} more to reach {target}. "
                "Want me to draft one simple campaign to help "
                "reach the milestone?"
            ),
            "cta": "binary_yes_no",
            "send_as": "vera",
            "template_name": "vera_milestone_v1",
            "template_params": [
                owner,
                metric,
                str(current),
                str(target),
                str(payload.get("is_imminent", False)),
            ],
            "rationale": (
                f"Milestone trigger selected for {metric}. "
                "The message uses the current value and target "
                "milestone to create a concrete, measurable "
                "next action."
            ),
        }

    # =========================================================
    # FESTIVAL
    # =========================================================

    if kind == "festival_upcoming":

        festival = payload.get(
            "festival",
            "an upcoming festival",
        )

        days_until = payload.get(
            "days_until",
            "?",
        )

        return {
            "body": (
                f"{owner}, {festival} is {days_until} days away. "
                "Want me to draft one timely campaign for your "
                "listing?"
            ),
            "cta": "binary_yes_no",
            "send_as": "vera",
            "template_name": "vera_festival_v1",
            "template_params": [
                owner,
                festival,
                str(days_until),
            ],
            "rationale": (
                "Festival trigger selected using the supplied "
                "festival and timing information."
            ),
        }

    # =========================================================
    # REGULATION CHANGE
    # =========================================================

    if kind == "regulation_change":

        title = payload.get(
            "title",
            "A regulatory update",
        )

        source = payload.get(
            "source",
            "",
        )

        actionable = payload.get(
            "actionable",
            "",
        )

        return {
            "body": (
                f"Dr. {owner}, there's a relevant regulatory "
                f"update: {title}. "
                f"{actionable} "
                f"Source: {source}. "
                "Want me to summarize the practical impact?"
            ),
            "cta": "binary_yes_no",
            "send_as": "vera",
            "template_name": "vera_regulation_v1",
            "template_params": [
                owner,
                title,
                actionable,
                source,
            ],
            "rationale": (
                "Regulation-change trigger selected from the "
                "provided regulatory payload and source."
            ),
        }

    # =========================================================
    # GENERIC FALLBACK
    # =========================================================

    return {
        "body": (
            f"{owner}, I found a relevant update for "
            f"{merchant_name}. Want me to take a closer look "
            "and suggest one next step?"
        ),
        "cta": "binary_yes_no",
        "send_as": "vera",
        "template_name": "vera_generic_merchant_v1",
        "template_params": [
            owner,
            merchant_name,
            kind,
        ],
        "rationale": (
            f"Generic merchant composer used for trigger kind "
            f"'{kind}' because no specialized composer was matched."
        ),
    }


def compose(
    category: dict[str, Any],
    merchant: dict[str, Any],
    trigger: dict[str, Any],
    customer: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Public composer entry point.

    Routes customer recall triggers to compose_recall
    and all merchant triggers to the generic merchant composer.
    """

    kind = trigger.get("kind", "")

    if kind == "recall_due":
        if customer is None:
            return {
                "body": "",
                "cta": "none",
                "send_as": "merchant_on_behalf",
                "template_name": "suppressed_missing_customer",
                "template_params": [],
                "rationale": (
                    "Customer recall trigger requires customer context."
                ),
            }

        return compose_recall(
            category=category,
            merchant=merchant,
            trigger=trigger,
            customer=customer,
        )

    return compose_generic_merchant_message(
        category=category,
        merchant=merchant,
        trigger=trigger,
    )