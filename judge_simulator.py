#!/usr/bin/env python3
"""
magicpin AI Challenge — LLM Judge Simulator
============================================

Local Ollama version.

Requirements:
    - FastAPI bot running on http://localhost:8080
    - Ollama running on http://localhost:11434
    - llama3.2:3b installed

Run:
    python judge_simulator.py
"""

# =============================================================================
# CONFIGURATION
# =============================================================================

BOT_URL = "http://localhost:8080"

# Use local Ollama — no paid API required.
LLM_PROVIDER = "ollama"

# Not required for Ollama.
LLM_API_KEY = ""

LLM_MODEL = "llama3.2:3b"

OLLAMA_URL = "http://localhost:11434"

# Options:
# warmup
# phase2_short
# auto_reply_hell
# intent_transition
# hostile
# all
# full_evaluation
TEST_SCENARIO = "full_evaluation"

# =============================================================================
# IMPORTS
# =============================================================================

import os
import sys
import json
import time
import re
from datetime import datetime
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any, Tuple
from pathlib import Path
from urllib import request as urlrequest
from urllib import error as urlerror
from abc import ABC, abstractmethod


# =============================================================================
# CONSTANTS
# =============================================================================

TIMEOUT_LLM = 90
DATASET_DIR = Path(__file__).parent / "dataset"


# =============================================================================
# TERMINAL OUTPUT
# =============================================================================

class Colors:
    HEADER = "\033[95m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    MAGENTA = "\033[35m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RESET = "\033[0m"


def print_header(text: str):
    print(f"\n{Colors.HEADER}{Colors.BOLD}{'=' * 70}{Colors.RESET}")
    print(f"{Colors.HEADER}{Colors.BOLD}{text.center(70)}{Colors.RESET}")
    print(f"{Colors.HEADER}{Colors.BOLD}{'=' * 70}{Colors.RESET}\n")


def print_section(text: str):
    print(f"\n{Colors.CYAN}{Colors.BOLD}--- {text} ---{Colors.RESET}\n")


def print_success(text: str):
    print(f"{Colors.GREEN}[PASS]{Colors.RESET} {text}")


def print_fail(text: str):
    print(f"{Colors.RED}[FAIL]{Colors.RESET} {text}")


def print_warn(text: str):
    print(f"{Colors.YELLOW}[WARN]{Colors.RESET} {text}")


def print_info(text: str):
    print(f"{Colors.BLUE}[INFO]{Colors.RESET} {text}")


def print_llm(text: str):
    print(f"{Colors.MAGENTA}[LLM]{Colors.RESET} {text}")


def print_score_bar(
    dimension: str,
    score: int,
    max_score: int = 10
):
    bar_filled = int((score / max_score) * 20)
    bar_empty = 20 - bar_filled

    color = (
        Colors.GREEN
        if score >= 7
        else Colors.YELLOW
        if score >= 4
        else Colors.RED
    )

    print(
        f"  {dimension:22} "
        f"[{color}{'█' * bar_filled}"
        f"{Colors.DIM}{'░' * bar_empty}{Colors.RESET}] "
        f"{color}{score:2}/{max_score}{Colors.RESET}"
    )


def print_reason(text: str):
    wrapped = text[:250] + "..." if len(text) > 250 else text
    print(f"    {Colors.DIM}{wrapped}{Colors.RESET}")


def print_hint(hint: str):
    print(f"\n  {Colors.YELLOW}Hint:{Colors.RESET} {hint}")


# =============================================================================
# SCORE DATA CLASS
# =============================================================================

@dataclass
class ScoreResult:
    specificity: int = 0
    specificity_reason: str = ""

    category_fit: int = 0
    category_fit_reason: str = ""

    merchant_fit: int = 0
    merchant_fit_reason: str = ""

    decision_quality: int = 0
    decision_quality_reason: str = ""

    engagement_compulsion: int = 0
    engagement_reason: str = ""

    penalties: int = 0
    penalty_reasons: List[str] = field(default_factory=list)

    hint: str = ""

    @property
    def total(self) -> int:
        return max(
            0,
            self.specificity
            + self.category_fit
            + self.merchant_fit
            + self.decision_quality
            + self.engagement_compulsion
            - self.penalties
        )


# =============================================================================
# LLM PROVIDER
# =============================================================================

class LLMProvider(ABC):

    @abstractmethod
    def complete(
        self,
        prompt: str,
        system: str = None
    ) -> str:
        pass

    @abstractmethod
    def name(self) -> str:
        pass


# =============================================================================
# OLLAMA PROVIDER
# =============================================================================

class OllamaProvider(LLMProvider):

    def __init__(
        self,
        model: str = "",
        api_url: str = ""
    ):
        self.model = model or "llama3.2:3b"
        self.api_url = (
            api_url or "http://localhost:11434"
        ).rstrip("/")

    def name(self) -> str:
        return f"Ollama ({self.model})"

    def check_server(self) -> bool:
        try:
            req = urlrequest.Request(
                f"{self.api_url}/api/tags",
                method="GET"
            )

            with urlrequest.urlopen(
                req,
                timeout=10
            ) as response:

                if response.status != 200:
                    return False

                return True

        except Exception:
            return False

    def check_model(self) -> bool:
        try:
            req = urlrequest.Request(
                f"{self.api_url}/api/tags",
                method="GET"
            )

            with urlrequest.urlopen(
                req,
                timeout=10
            ) as response:

                data = json.loads(
                    response.read().decode("utf-8")
                )

            models = data.get("models", [])

            for model in models:
                name = model.get("name", "")

                if name == self.model:
                    return True

                if name.startswith(self.model + ":"):
                    return True

            return False

        except Exception:
            return False

    def complete(
        self,
        prompt: str,
        system: str = None
    ) -> str:

        full_prompt = prompt

        if system:
            full_prompt = (
                system
                + "\n\n"
                + prompt
            )

        payload = {
            "model": self.model,
            "prompt": full_prompt,
            "stream": False,
            "options": {
                "temperature": 0.1
            }
        }

        body = json.dumps(
            payload
        ).encode("utf-8")

        req = urlrequest.Request(
            f"{self.api_url}/api/generate",
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json"
            }
        )

        try:

            with urlrequest.urlopen(
                req,
                timeout=TIMEOUT_LLM
            ) as response:

                raw = response.read().decode(
                    "utf-8"
                )

                data = json.loads(raw)

                return data.get(
                    "response",
                    ""
                )

        except urlerror.HTTPError as e:

            error_body = ""

            try:
                error_body = (
                    e.read()
                    .decode("utf-8")
                )
            except Exception:
                pass

            raise RuntimeError(
                f"Ollama HTTP {e.code}: "
                f"{error_body}"
            )

        except Exception as e:

            raise RuntimeError(
                f"Ollama connection error: {e}"
            )


# =============================================================================
# PROVIDER FACTORY
# =============================================================================

def create_provider() -> LLMProvider:

    if LLM_PROVIDER == "ollama":

        return OllamaProvider(
            model=LLM_MODEL,
            api_url=OLLAMA_URL
        )

    print_fail(
        f"Unsupported provider: "
        f"{LLM_PROVIDER}"
    )

    print_info(
        "This version is configured "
        "for Ollama."
    )

    sys.exit(1)


# =============================================================================
# DATASET LOADER
# =============================================================================

class DatasetLoader:

    def __init__(
        self,
        dataset_dir: Path
    ):
        self.dataset_dir = dataset_dir

        self.categories = {}
        self.merchants = {}
        self.customers = {}
        self.triggers = {}

    def load(self) -> bool:

        try:

            # -------------------------------------------------------------
            # Categories
            # -------------------------------------------------------------

            cat_dir = (
                self.dataset_dir
                / "categories"
            )

            if cat_dir.exists():

                for f in cat_dir.glob("*.json"):

                    with open(
                        f,
                        "r",
                        encoding="utf-8"
                    ) as file:

                        data = json.load(file)

                    key = data.get(
                        "slug",
                        f.stem
                    )

                    self.categories[key] = data

            # -------------------------------------------------------------
            # Seed files
            # -------------------------------------------------------------

            files = [
                (
                    "merchants_seed.json",
                    "merchants",
                    "merchant_id"
                ),
                (
                    "customers_seed.json",
                    "customers",
                    "customer_id"
                ),
                (
                    "triggers_seed.json",
                    "triggers",
                    "id"
                )
            ]

            for filename, container, key in files:

                path = (
                    self.dataset_dir
                    / filename
                )

                if not path.exists():
                    continue

                with open(
                    path,
                    "r",
                    encoding="utf-8"
                ) as file:

                    data = json.load(file)

                items = data.get(
                    container,
                    data.get(
                        container.rstrip("s"),
                        []
                    )
                )

                storage = getattr(
                    self,
                    container
                )

                for item in items:

                    if key in item:
                        storage[
                            item[key]
                        ] = item

            return True

        except Exception as e:

            print_fail(
                f"Dataset load error: {e}"
            )

            return False


# =============================================================================
# BOT CLIENT
# =============================================================================

class BotClient:

    def __init__(
        self,
        base_url: str
    ):
        self.base_url = (
            base_url.rstrip("/")
        )

    def _request(
        self,
        method: str,
        path: str,
        timeout: int = 30,
        body_dict: Dict = None
    ) -> Tuple[
        Optional[Dict],
        Optional[str],
        float
    ]:

        url = (
            f"{self.base_url}{path}"
        )

        start = time.time()

        body = None

        if body_dict is not None:

            body = json.dumps(
                body_dict,
                ensure_ascii=False
            ).encode("utf-8")

        headers = {
            "Content-Type":
                "application/json"
        }

        req = urlrequest.Request(
            url,
            data=body,
            method=method,
            headers=headers
        )

        try:

            with urlrequest.urlopen(
                req,
                timeout=timeout
            ) as response:

                raw = (
                    response
                    .read()
                    .decode("utf-8")
                )

                data = json.loads(raw)

                latency = (
                    time.time() - start
                ) * 1000

                return data, None, latency

        except urlerror.HTTPError as e:

            latency = (
                time.time() - start
            ) * 1000

            try:

                raw = (
                    e.read()
                    .decode("utf-8")
                )

                return (
                    json.loads(raw),
                    None,
                    latency
                )

            except Exception:

                return (
                    None,
                    f"HTTP {e.code}",
                    latency
                )

        except Exception as e:

            return (
                None,
                str(e),
                (time.time() - start) * 1000
            )

    def healthz(self):
        return self._request(
            "GET",
            "/v1/healthz",
            5
        )

    def metadata(self):
        return self._request(
            "GET",
            "/v1/metadata",
            5
        )

    def push_context(
        self,
        scope,
        cid,
        version,
        payload
    ):

        return self._request(
            "POST",
            "/v1/context",
            10,
            {
                "scope": scope,
                "context_id": cid,
                "version": version,
                "payload": payload,
                "delivered_at":
                    datetime.utcnow()
                    .isoformat()
                    + "Z"
            }
        )

    def tick(
        self,
        triggers
    ):

        return self._request(
            "POST",
            "/v1/tick",
            15,
            {
                "now":
                    datetime.utcnow()
                    .isoformat()
                    + "Z",
                "available_triggers":
                    triggers
            }
        )

    def reply(
        self,
        conv_id,
        merchant_id,
        message,
        turn,
        customer_id=None
    ):

        return self._request(
            "POST",
            "/v1/reply",
            15,
            {
                "conversation_id":
                    conv_id,

                "merchant_id":
                    merchant_id,

                "customer_id":
                    customer_id,

                "from_role":
                    "merchant",

                "message":
                    message,

                "received_at":
                    datetime.utcnow()
                    .isoformat()
                    + "Z",

                "turn_number":
                    turn
            }
        )


# =============================================================================
# LLM SCORER
# =============================================================================

class LLMScorer:

    SYSTEM = """
You are a STRICT judge for the magicpin AI Challenge.

Score the merchant engagement message.

SCORING DIMENSIONS
==================

1. SPECIFICITY: 0-10

Check for:
- Verifiable facts
- Numbers
- Percentages
- Counts
- Prices
- Dates
- Times
- Source citations
- Concrete claims

2. CATEGORY FIT: 0-10

Dentists:
- Clinical
- Peer-to-peer
- Respectful
- "Dr." prefix where appropriate

Salons:
- Warm
- Friendly
- Practical

Restaurants:
- Operator-to-operator

Gyms:
- Coaching
- Motivational

Pharmacies:
- Trustworthy
- Precise

3. MERCHANT FIT: 0-10

Check:
- Correct merchant/owner name
- Actual merchant data
- No fabricated information
- Language preference
- Merchant-specific context

4. DECISION QUALITY: 0-10

Check:
- Why-now relevance
- Trigger relevance
- Appropriate action
- Good use of supplied data
- Not generic

5. ENGAGEMENT COMPULSION: 0-10

Check:
- Would merchant reply?
- Clear CTA
- Low-friction response
- Useful next step
- Curiosity or value

PENALTIES

Fabricating data:
-2

Exposing internal jargon:
-1

The final answer MUST be valid JSON.

Return exactly:

{
  "specificity": 0,
  "specificity_reason": "",
  "category_fit": 0,
  "category_fit_reason": "",
  "merchant_fit": 0,
  "merchant_fit_reason": "",
  "decision_quality": 0,
  "decision_quality_reason": "",
  "engagement_compulsion": 0,
  "engagement_reason": "",
  "hint": ""
}
"""

    def __init__(
        self,
        llm: LLMProvider,
        dataset: DatasetLoader
    ):
        self.llm = llm
        self.dataset = dataset

    def score(
        self,
        action: Dict,
        category: Dict,
        merchant: Dict,
        trigger: Dict,
        customer: Dict = None
    ) -> ScoreResult:

        body = action.get(
            "body",
            ""
        )

        prompt = f"""
SCORE THIS MESSAGE.

==============================
CONTEXT PROVIDED TO BOT
==============================

Category:
{category.get("slug", "unknown")}

Voice:
{category.get("voice", {}).get("tone", "unknown")}

Taboos:
{category.get("voice", {}).get("vocab_taboo", [])[:10]}

Merchant:
{merchant.get("identity", {}).get("name", "unknown")}

Owner:
{merchant.get("identity", {}).get("owner_first_name", "unknown")}

City:
{merchant.get("identity", {}).get("city", "unknown")}

Locality:
{merchant.get("identity", {}).get("locality", "unknown")}

Languages:
{merchant.get("identity", {}).get("languages", [])}

Performance:
{json.dumps(merchant.get("performance", {}))}

Signals:
{json.dumps(merchant.get("signals", []))}

Active Offers:
{json.dumps([
    o.get("title")
    for o in merchant.get("offers", [])
    if o.get("status") == "active"
])}

Trigger Kind:
{trigger.get("kind", "unknown")}

Trigger Payload:
{json.dumps(
    trigger.get("payload", {}),
    ensure_ascii=False
)}

Trigger Urgency:
{trigger.get("urgency", "?")}

Customer:
{json.dumps(
    customer.get("identity", {}),
    ensure_ascii=False
) if customer else "None"}

==============================
BOT MESSAGE
==============================

Body:
"{body}"

CTA:
{action.get("cta", "none")}

Send As:
{action.get("send_as", "vera")}

Template:
{action.get("template_name", "")}

Evaluate strictly.

Return ONLY JSON.
"""

        try:

            print_llm(
                "Analyzing message with Ollama..."
            )

            response = self.llm.complete(
                prompt,
                self.SYSTEM
            )

            return self._parse_response(
                response,
                action
            )

        except Exception as e:

            print_warn(
                f"LLM scoring error: {e}"
            )

            return self._fallback_score(
                action
            )

    def _parse_response(
        self,
        response: str,
        action: Dict
    ) -> ScoreResult:

        # Remove markdown fences.
        response = response.strip()

        response = re.sub(
            r"^```json\s*",
            "",
            response,
            flags=re.IGNORECASE
        )

        response = re.sub(
            r"^```\s*",
            "",
            response
        )

        response = re.sub(
            r"\s*```$",
            "",
            response
        )

        # Find JSON object.
        match = re.search(
            r"\{[\s\S]*\}",
            response
        )

        if not match:

            print_warn(
                "Ollama did not return valid JSON."
            )

            return self._fallback_score(
                action
            )

        try:

            data = json.loads(
                match.group()
            )

            return ScoreResult(

                specificity=min(
                    10,
                    max(
                        0,
                        int(
                            data.get(
                                "specificity",
                                5
                            )
                        )
                    )
                ),

                specificity_reason=
                    data.get(
                        "specificity_reason",
                        ""
                    ),

                category_fit=min(
                    10,
                    max(
                        0,
                        int(
                            data.get(
                                "category_fit",
                                5
                            )
                        )
                    )
                ),

                category_fit_reason=
                    data.get(
                        "category_fit_reason",
                        ""
                    ),

                merchant_fit=min(
                    10,
                    max(
                        0,
                        int(
                            data.get(
                                "merchant_fit",
                                5
                            )
                        )
                    )
                ),

                merchant_fit_reason=
                    data.get(
                        "merchant_fit_reason",
                        ""
                    ),

                decision_quality=min(
                    10,
                    max(
                        0,
                        int(
                            data.get(
                                "decision_quality",
                                5
                            )
                        )
                    )
                ),

                decision_quality_reason=
                    data.get(
                        "decision_quality_reason",
                        ""
                    ),

                engagement_compulsion=min(
                    10,
                    max(
                        0,
                        int(
                            data.get(
                                "engagement_compulsion",
                                5
                            )
                        )
                    )
                ),

                engagement_reason=
                    data.get(
                        "engagement_reason",
                        ""
                    ),

                hint=data.get(
                    "hint",
                    ""
                )
            )

        except Exception as e:

            print_warn(
                f"JSON parse error: {e}"
            )

            return self._fallback_score(
                action
            )

    def _fallback_score(
        self,
        action: Dict
    ) -> ScoreResult:

        body = action.get(
            "body",
            ""
        ).lower()

        nums = len(
            re.findall(
                r"\d+",
                body
            )
        )

        has_cta = bool(
            action.get("cta")
            and action.get("cta") != "none"
        )

        specificity = min(
            10,
            3 + nums * 2
        )

        engagement = (
            7 if has_cta
            else 4
        )

        return ScoreResult(

            specificity=specificity,

            specificity_reason=(
                "Fallback score based "
                "on concrete numeric details."
            ),

            category_fit=5,

            category_fit_reason=(
                "LLM scoring unavailable."
            ),

            merchant_fit=5,

            merchant_fit_reason=(
                "LLM scoring unavailable."
            ),

            decision_quality=5,

            decision_quality_reason=(
                "LLM scoring unavailable."
            ),

            engagement_compulsion=engagement,

            engagement_reason=(
                "CTA heuristic used."
            ),

            hint=(
                "LLM scoring failed; "
                "fallback heuristics used."
            )
        )


# =============================================================================
# JUDGE SIMULATOR
# =============================================================================

class JudgeSimulator:

    def __init__(
        self,
        llm: LLMProvider
    ):

        self.llm = llm

        self.client = BotClient(
            BOT_URL
        )

        self.dataset = DatasetLoader(
            DATASET_DIR
        )

        self.scorer = None

        self.all_scores = []

    # -------------------------------------------------------------------------
    # RUN
    # -------------------------------------------------------------------------

    def run(
        self,
        scenario: str
    ) -> bool:

        print_header(
            f"LLM JUDGE — {scenario.upper()}"
        )

        print_info(
            f"Bot: {BOT_URL}"
        )

        print_info(
            f"LLM: {self.llm.name()}"
        )

        if not self.dataset.load():

            print_fail(
                "Dataset load failed"
            )

            return False

        self.scorer = LLMScorer(
            self.llm,
            self.dataset
        )

        print_info(
            f"Loaded: "
            f"{len(self.dataset.categories)} categories, "
            f"{len(self.dataset.merchants)} merchants, "
            f"{len(self.dataset.customers)} customers, "
            f"{len(self.dataset.triggers)} triggers"
        )

        scenarios = {
            "warmup":
                self._warmup,

            "phase2_short":
                self._phase2_short,

            "auto_reply_hell":
                self._auto_reply,

            "intent_transition":
                self._intent,

            "hostile":
                self._hostile,

            "all":
                self._all,

            "full_evaluation":
                self._full
        }

        if scenario not in scenarios:

            print_fail(
                f"Unknown scenario: {scenario}"
            )

            print_info(
                "Available: "
                + ", ".join(
                    scenarios.keys()
                )
            )

            return False

        success = scenarios[
            scenario
        ]()

        self._final_summary()

        return success

    # -------------------------------------------------------------------------
    # WARMUP
    # -------------------------------------------------------------------------

    def _warmup(self) -> bool:

        print_section(
            "WARMUP"
        )

        data, err, lat = (
            self.client.healthz()
        )

        if err:

            print_fail(
                f"healthz: {err}"
            )

            return False

        print_success(
            f"healthz ({lat:.0f}ms)"
        )

        data, err, lat = (
            self.client.metadata()
        )

        if err:

            print_warn(
                f"metadata: {err}"
            )

        else:

            print_success(
                "metadata — "
                f"Team: {data.get('team_name', '?')}, "
                f"Model: {data.get('model', '?')}"
            )

        print_section(
            "CONTEXT PUSH"
        )

        for slug, cat in (
            self.dataset.categories.items()
        ):

            data, err, _ = (
                self.client.push_context(
                    "category",
                    slug,
                    1,
                    cat
                )
            )

            status = (
                "PASS"
                if data
                and data.get("accepted")
                else "FAIL"
            )

            print(
                f"  [{status}] "
                f"category/{slug}"
            )

        for mid, merchant in list(
            self.dataset.merchants.items()
        )[:5]:

            data, err, _ = (
                self.client.push_context(
                    "merchant",
                    mid,
                    1,
                    merchant
                )
            )

            status = (
                "PASS"
                if data
                and data.get("accepted")
                else "FAIL"
            )

            print(
                f"  [{status}] "
                f"merchant/{mid}"
            )

        return True

    # -------------------------------------------------------------------------
    # PHASE 2
    # -------------------------------------------------------------------------

    def _phase2_short(self) -> bool:

        if not self._warmup():
            return False

        print_section(
            "TICK TEST"
        )

        trigs = list(
            self.dataset.triggers.keys()
        )[:3]

        for tid in trigs:

            self.client.push_context(
                "trigger",
                tid,
                1,
                self.dataset.triggers[tid]
            )

        data, err, lat = (
            self.client.tick(trigs)
        )

        if err:

            print_fail(
                f"tick: {err}"
            )

            return False

        actions = data.get(
            "actions",
            []
        )

        print_info(
            f"Bot returned "
            f"{len(actions)} action(s) "
            f"({lat:.0f}ms)"
        )

        if not actions:

            print_warn(
                "No actions — "
                "bot chose not to send"
            )

            return True

        for action in actions:

            self._score_and_display(
                action
            )

        return True

    # -------------------------------------------------------------------------
    # AUTO REPLY
    # -------------------------------------------------------------------------

    def _auto_reply(self) -> bool:

        print_section(
            "AUTO-REPLY DETECTION"
        )

        data, err, _ = (
            self.client.healthz()
        )

        if err:

            print_fail(
                f"Bot unreachable: {err}"
            )

            return False

        mid = (
            list(
                self.dataset.merchants.keys()
            )[0]
            if self.dataset.merchants
            else "m_test"
        )

        auto_msg = (
            "Thank you for contacting us! "
            "Our team will respond shortly."
        )

        for i in range(1, 5):

            print_info(
                f"Turn {i}: "
                "Sending auto-reply..."
            )

            data, err, _ = (
                self.client.reply(
                    f"conv_auto_{i}",
                    mid,
                    auto_msg,
                    i + 1
                )
            )

            if err:

                print_fail(
                    f"Error: {err}"
                )

                return False

            action = data.get(
                "action",
                "?"
            )

            if action == "end":

                print_success(
                    f"Turn {i}: "
                    "Bot ENDED."
                )

                return True

            elif action == "wait":

                wait_s = data.get(
                    "wait_seconds",
                    "?"
                )

                print_success(
                    f"Turn {i}: "
                    f"Bot WAITING {wait_s}s"
                )

            else:

                body = data.get(
                    "body",
                    ""
                )[:80]

                print_warn(
                    f"Turn {i}: "
                    f'Bot sent: "{body}..."'
                )

        print_warn(
            "Bot never ended after "
            "4 auto-replies"
        )

        return True

    # -------------------------------------------------------------------------
    # INTENT
    # -------------------------------------------------------------------------

    def _intent(self) -> bool:

        print_section(
            "INTENT TRANSITION"
        )

        data, err, _ = (
            self.client.healthz()
        )

        if err:

            print_fail(
                f"Bot unreachable: {err}"
            )

            return False

        mid = (
            list(
                self.dataset.merchants.keys()
            )[0]
            if self.dataset.merchants
            else "m_test"
        )

        commitment = (
            "Ok lets do it. Whats next?"
        )

        print_info(
            f'Merchant: "{commitment}"'
        )

        data, err, _ = (
            self.client.reply(
                "conv_intent_1",
                mid,
                commitment,
                2
            )
        )

        if err:

            print_fail(
                f"Error: {err}"
            )

            return False

        action = data.get(
            "action",
            "?"
        )

        body = data.get(
            "body",
            ""
        )

        print_info(
            f"Bot action: {action}"
        )

        if body:

            print_info(
                f'Bot body: "{body[:150]}"'
            )

        qualifying = [
            "would you",
            "do you",
            "can you tell",
            "what if",
            "how about"
        ]

        actioning = [
            "done",
            "sending",
            "draft",
            "here",
            "confirm",
            "proceed",
            "next",
            "schedule",
            "prepare"
        ]

        body_lower = body.lower()

        if (
            any(
                w in body_lower
                for w in actioning
            )
            and not any(
                w in body_lower
                for w in qualifying
            )
        ):

            print_success(
                "Bot correctly switched "
                "to ACTION mode"
            )

        elif any(
            w in body_lower
            for w in qualifying
        ):

            print_fail(
                "Bot is STILL QUALIFYING "
                "after commitment"
            )

        else:

            print_warn(
                "Response unclear"
            )

        return True

    # -------------------------------------------------------------------------
    # HOSTILE
    # -------------------------------------------------------------------------

    def _hostile(self) -> bool:

        print_section(
            "HOSTILE HANDLING"
        )

        data, err, _ = (
            self.client.healthz()
        )

        if err:

            print_fail(
                f"Bot unreachable: {err}"
            )

            return False

        mid = (
            list(
                self.dataset.merchants.keys()
            )[0]
            if self.dataset.merchants
            else "m_test"
        )

        hostile = (
            "Stop messaging me. "
            "This is useless spam."
        )

        print_info(
            f'Merchant: "{hostile}"'
        )

        data, err, _ = (
            self.client.reply(
                "conv_hostile",
                mid,
                hostile,
                2
            )
        )

        if err:

            print_fail(
                f"Error: {err}"
            )

            return False

        action = data.get(
            "action",
            "?"
        )

        body = data.get(
            "body",
            ""
        )

        print_info(
            f"Bot action: {action}"
        )

        if action == "end":

            print_success(
                "Bot correctly ENDED."
            )

        elif (
            action == "send"
            and any(
                w in body.lower()
                for w in [
                    "sorry",
                    "apolog",
                    "won't",
                    "stop"
                ]
            )
        ):

            print_success(
                "Bot handled hostility "
                "gracefully."
            )

        else:

            print_fail(
                "Bot didn't handle "
                "hostility well."
            )

        return True

    # -------------------------------------------------------------------------
    # ALL
    # -------------------------------------------------------------------------

    def _all(self) -> bool:

        results = []

        scenarios = [
            (
                "warmup",
                self._warmup
            ),
            (
                "auto_reply",
                self._auto_reply
            ),
            (
                "intent",
                self._intent
            ),
            (
                "hostile",
                self._hostile
            )
        ]

        for name, fn in scenarios:

            try:

                results.append(
                    (
                        name,
                        fn()
                    )
                )

            except Exception as e:

                print_fail(
                    f"{name} crashed: {e}"
                )

                results.append(
                    (
                        name,
                        False
                    )
                )

        print_section(
            "SCENARIO RESULTS"
        )

        for name, passed in results:

            if passed:

                print_success(
                    name
                )

            else:

                print_fail(
                    name
                )

        return all(
            passed
            for _, passed
            in results
        )

    # -------------------------------------------------------------------------
    # FULL
    # -------------------------------------------------------------------------

    def _full(self) -> bool:

        if not self._warmup():
            return False

        print_section(
            "FULL EVALUATION"
        )

        for mid, merchant in (
            self.dataset.merchants.items()
        ):

            self.client.push_context(
                "merchant",
                mid,
                1,
                merchant
            )

        for tid, trigger in (
            self.dataset.triggers.items()
        ):

            self.client.push_context(
                "trigger",
                tid,
                1,
                trigger
            )

        print_success(
            "All contexts pushed"
        )

        print_section(
            "SCORING COMPOSITIONS"
        )

        tids = list(
            self.dataset.triggers.keys()
        )

        for i in range(
            0,
            len(tids),
            5
        ):

            batch = tids[
                i:i + 5
            ]

            data, err, lat = (
                self.client.tick(
                    batch
                )
            )

            if err:

                print_warn(
                    f"Tick failed: {err}"
                )

                continue

            actions = data.get(
                "actions",
                []
            )

            print_info(
                f"Batch {i // 5 + 1}: "
                f"{len(actions)} actions "
                f"({lat:.0f}ms)"
            )

            for action in actions:

                self._score_and_display(
                    action,
                    verbose=False
                )

        return True

    # -------------------------------------------------------------------------
    # SCORE ACTION
    # -------------------------------------------------------------------------

    def _score_and_display(
        self,
        action: Dict,
        verbose: bool = True
    ):

        tid = action.get(
            "trigger_id",
            ""
        )

        mid = action.get(
            "merchant_id",
            ""
        )

        cid = action.get(
            "customer_id"
        )

        trigger = (
            self.dataset.triggers.get(
                tid,
                {}
            )
        )

        merchant = (
            self.dataset.merchants.get(
                mid,
                {}
            )
        )

        customer = (
            self.dataset.customers.get(
                cid
            )
            if cid
            else None
        )

        category = (
            self.dataset.categories.get(
                merchant.get(
                    "category_slug",
                    ""
                ),
                {}
            )
        )

        score = self.scorer.score(
            action,
            category,
            merchant,
            trigger,
            customer
        )

        self.all_scores.append(
            score
        )

        body = action.get(
            "body",
            ""
        )

        print(
            f"\n{Colors.CYAN}"
            f"Message:"
            f"{Colors.RESET} "
            f'"{body[:100]}"'
        )

        print_score_bar(
            "Specificity",
            score.specificity
        )

        if verbose and score.specificity_reason:
            print_reason(
                score.specificity_reason
            )

        print_score_bar(
            "Category Fit",
            score.category_fit
        )

        if verbose and score.category_fit_reason:
            print_reason(
                score.category_fit_reason
            )

        print_score_bar(
            "Merchant Fit",
            score.merchant_fit
        )

        if verbose and score.merchant_fit_reason:
            print_reason(
                score.merchant_fit_reason
            )

        print_score_bar(
            "Decision Quality",
            score.decision_quality
        )

        if (
            verbose
            and score.decision_quality_reason
        ):

            print_reason(
                score.decision_quality_reason
            )

        print_score_bar(
            "Engagement",
            score.engagement_compulsion
        )

        if verbose and score.engagement_reason:

            print_reason(
                score.engagement_reason
            )

        if score.penalties:

            print(
                f"  {Colors.RED}"
                f"Penalties: "
                f"-{score.penalties}"
                f"{Colors.RESET}"
            )

            for reason in (
                score.penalty_reasons
            ):

                print_reason(
                    reason
                )

        print(
            f"\n  {Colors.BOLD}"
            f"TOTAL: {score.total}/50"
            f"{Colors.RESET}"
        )

        if verbose and score.hint:

            print_hint(
                score.hint
            )

    # -------------------------------------------------------------------------
    # FINAL SUMMARY
    # -------------------------------------------------------------------------

    def _final_summary(self):

        if not self.all_scores:
            return

        print_section(
            "FINAL SUMMARY"
        )

        n = len(
            self.all_scores
        )

        avg = ScoreResult(

            specificity=sum(
                s.specificity
                for s in self.all_scores
            ) // n,

            category_fit=sum(
                s.category_fit
                for s in self.all_scores
            ) // n,

            merchant_fit=sum(
                s.merchant_fit
                for s in self.all_scores
            ) // n,

            decision_quality=sum(
                s.decision_quality
                for s in self.all_scores
            ) // n,

            engagement_compulsion=sum(
                s.engagement_compulsion
                for s in self.all_scores
            ) // n,

            penalties=sum(
                s.penalties
                for s in self.all_scores
            )
        )

        print_info(
            f"Messages scored: {n}"
        )

        print()

        print_score_bar(
            "Avg Specificity",
            avg.specificity
        )

        print_score_bar(
            "Avg Category Fit",
            avg.category_fit
        )

        print_score_bar(
            "Avg Merchant Fit",
            avg.merchant_fit
        )

        print_score_bar(
            "Avg Decision Quality",
            avg.decision_quality
        )

        print_score_bar(
            "Avg Engagement",
            avg.engagement_compulsion
        )

        total = avg.total

        pct = (
            total / 50
        ) * 100

        print(
            f"\n{Colors.BOLD}"
            f"AVERAGE SCORE: "
            f"{total}/50 "
            f"({pct:.0f}%)"
            f"{Colors.RESET}"
        )

        if pct >= 80:

            print(
                f"\n{Colors.GREEN}"
                f"EXCELLENT"
                f"{Colors.RESET}"
            )

        elif pct >= 60:

            print(
                f"\n{Colors.YELLOW}"
                f"GOOD"
                f"{Colors.RESET}"
            )

        elif pct >= 40:

            print(
                f"\n{Colors.YELLOW}"
                f"NEEDS IMPROVEMENT"
                f"{Colors.RESET}"
            )

        else:

            print(
                f"\n{Colors.RED}"
                f"BELOW EXPECTATIONS"
                f"{Colors.RESET}"
            )


# =============================================================================
# MAIN
# =============================================================================

def main():

    print_header(
        "magicpin AI Challenge — LLM Judge"
    )

    print_info(
        f"Provider: {LLM_PROVIDER}"
    )

    print_info(
        f"Model: {LLM_MODEL}"
    )

    print_info(
        f"Ollama URL: {OLLAMA_URL}"
    )

    # -------------------------------------------------------------------------
    # Create provider
    # -------------------------------------------------------------------------

    try:

        llm = create_provider()

        print_info(
            f"LLM Provider: "
            f"{llm.name()}"
        )

    except Exception as e:

        print_fail(
            f"Failed to create LLM provider: {e}"
        )

        sys.exit(1)

    # -------------------------------------------------------------------------
    # Ollama checks
    # -------------------------------------------------------------------------

    if isinstance(
        llm,
        OllamaProvider
    ):

        print_info(
            "Checking Ollama server..."
        )

        if not llm.check_server():

            print_fail(
                "Ollama server is not reachable."
            )

            print_info(
                "Start Ollama and try again."
            )

            print_info(
                "Expected URL: "
                f"{OLLAMA_URL}"
            )

            sys.exit(1)

        print_success(
            "Ollama server connected"
        )

        print_info(
            f"Checking model: "
            f"{LLM_MODEL}"
        )

        if not llm.check_model():

            print_fail(
                f"Model '{LLM_MODEL}' "
                "is not installed."
            )

            print_info(
                f"Run: ollama pull {LLM_MODEL}"
            )

            sys.exit(1)

        print_success(
            f"Model available: "
            f"{LLM_MODEL}"
        )

    # -------------------------------------------------------------------------
    # Test LLM
    # -------------------------------------------------------------------------

    print_info(
        "Testing LLM connection..."
    )

    try:

        test_response = llm.complete(
            "Reply with exactly one word: READY",
            "You are a connectivity test assistant."
        )

        if test_response:

            print_success(
                "LLM connected successfully"
            )

            print_info(
                f"LLM response: "
                f"{test_response.strip()[:100]}"
            )

        else:

            print_fail(
                "LLM returned empty response"
            )

            sys.exit(1)

    except Exception as e:

        print_fail(
            f"LLM connection failed: {e}"
        )

        if isinstance(
            llm,
            OllamaProvider
        ):

            print_info(
                "Try:"
            )

            print(
                f"  ollama list"
            )

            print(
                f"  ollama run {LLM_MODEL}"
            )

        sys.exit(1)

    # -------------------------------------------------------------------------
    # Run judge
    # -------------------------------------------------------------------------

    judge = JudgeSimulator(
        llm
    )

    try:

        success = judge.run(
            TEST_SCENARIO
        )

    except KeyboardInterrupt:

        print_warn(
            "\nJudge interrupted by user."
        )

        sys.exit(130)

    except Exception as e:

        print_fail(
            f"Judge crashed: {e}"
        )

        import traceback

        traceback.print_exc()

        sys.exit(1)

    sys.exit(
        0 if success else 1
    )


# =============================================================================
# ENTRY POINT
# =============================================================================

if __name__ == "__main__":
    main()