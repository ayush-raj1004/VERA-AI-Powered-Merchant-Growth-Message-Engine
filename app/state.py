from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
from threading import RLock
from typing import Any


class VeraState:
    """In-memory state store for the VERA bot."""

    def __init__(self) -> None:
        self._lock = RLock()

        # Contexts pushed by the judge
        self.contexts: dict[str, dict[str, dict[str, Any]]] = {
            "category": {},
            "merchant": {},
            "customer": {},
            "trigger": {},
        }

        # Conversation state
        self.conversations: dict[str, dict[str, Any]] = {}

        # Suppression tracking
        self.sent_suppression_keys: set[str] = set()
        self.suppressed_conversations: set[str] = set()

        # Used by /healthz
        self.started_at = datetime.now(timezone.utc)

    def store_context(
        self,
        scope: str,
        context_id: str,
        version: int,
        payload: dict[str, Any],
        delivered_at: str | None = None,
    ) -> tuple[bool, str | None, int | None]:

        if scope not in self.contexts:
            raise ValueError(f"Unsupported scope: {scope}")

        if not context_id:
            raise ValueError("context_id is required")

        if version < 1:
            raise ValueError("version must be >= 1")

        with self._lock:
            existing = self.contexts[scope].get(context_id)

            # Same or older version = stale
            if existing is not None:
                current_version = int(existing["version"])

                if version <= current_version:
                    return False, "stale_version", current_version

            # New version or new context
            self.contexts[scope][context_id] = {
                "version": version,
                "payload": deepcopy(payload),
                "delivered_at": delivered_at,
                "stored_at": datetime.now(timezone.utc).isoformat(),
            }

            return True, None, version

    def get_context(
        self,
        scope: str,
        context_id: str,
    ) -> dict[str, Any] | None:

        with self._lock:
            item = self.contexts.get(scope, {}).get(context_id)

            if item is None:
                return None

            return deepcopy(item["payload"])

    def get_context_version(
        self,
        scope: str,
        context_id: str,
    ) -> int | None:

        with self._lock:
            item = self.contexts.get(scope, {}).get(context_id)

            if item is None:
                return None

            return int(item["version"])

    def context_counts(self) -> dict[str, int]:
        """Return number of loaded contexts."""

        with self._lock:
            return {
                scope: len(values)
                for scope, values in self.contexts.items()
            }

    def mark_suppression_sent(
        self,
        suppression_key: str,
    ) -> None:

        if not suppression_key:
            return

        with self._lock:
            self.sent_suppression_keys.add(suppression_key)

    def is_suppressed(
        self,
        suppression_key: str,
    ) -> bool:

        if not suppression_key:
            return False

        with self._lock:
            return suppression_key in self.sent_suppression_keys

    def get_or_create_conversation(
        self,
        conversation_id: str,
        merchant_id: str,
        customer_id: str | None,
        trigger_id: str | None = None,
    ) -> dict[str, Any]:

        with self._lock:

            if conversation_id not in self.conversations:

                self.conversations[conversation_id] = {
                    "conversation_id": conversation_id,
                    "merchant_id": merchant_id,
                    "customer_id": customer_id,
                    "trigger_id": trigger_id,
                    "turns": [],
                    "auto_reply_count": 0,
                    "real_reply_count": 0,
                    "ended": False,
                    "last_body": None,
                }

            return self.conversations[conversation_id]

    def get_conversation(
        self,
        conversation_id: str,
    ) -> dict[str, Any] | None:

        with self._lock:
            return self.conversations.get(conversation_id)

    def add_turn(
        self,
        conversation_id: str,
        turn: dict[str, Any],
    ) -> None:

        with self._lock:

            conversation = self.conversations.get(conversation_id)

            if conversation is None:
                raise KeyError(
                    f"Conversation not found: {conversation_id}"
                )

            conversation["turns"].append(deepcopy(turn))

    def mark_conversation_ended(
        self,
        conversation_id: str,
    ) -> None:

        with self._lock:

            conversation = self.conversations.get(conversation_id)

            if conversation is not None:
                conversation["ended"] = True

            self.suppressed_conversations.add(conversation_id)

    def is_conversation_ended(
        self,
        conversation_id: str,
    ) -> bool:

        with self._lock:

            if conversation_id in self.suppressed_conversations:
                return True

            conversation = self.conversations.get(conversation_id)

            if conversation is None:
                return False

            return bool(conversation["ended"])