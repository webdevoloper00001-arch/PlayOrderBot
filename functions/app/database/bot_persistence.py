"""
Lightweight Firestore-backed Persistence for python-telegram-bot Application.

Persists per-user context state (`user_data`) and named `ConversationHandler`
state cleanly across serverless cold starts and restarts without binary files
or heavy cold-start collection scans (reads per active user on demand and
writes only when state actually changes, conserving Spark Free Tier quota).
"""

import json
import logging
from typing import Any, Dict, List, MutableMapping, Optional, Tuple

from telegram.ext import BasePersistence, PersistenceInput

logger = logging.getLogger("PlayOrderBot.BotPersistence")


def _encode_conv_key(key: Tuple[Any, ...]) -> str:
    return json.dumps(list(key), separators=(",", ":"))


def _decode_conv_key(raw: str) -> Tuple[Any, ...]:
    parsed = json.loads(raw)
    return tuple(int(item) if isinstance(item, int) else item for item in parsed)


class FirestoreBotPersistence(BasePersistence):
    """Stores Telegram bot `user_data`, `chat_data`, and `conversations` in Firestore."""

    def __init__(self, firestore_repo: Any, update_interval: float = 0.0) -> None:
        super().__init__(
            store_data=PersistenceInput(
                user_data=True,
                chat_data=True,
                bot_data=False,
                callback_data=False,
            ),
            update_interval=update_interval,
        )
        self.repo = firestore_repo
        self._user_cache: Dict[int, str] = {}
        self._chat_cache: Dict[int, str] = {}
        self._conversations: Dict[str, Dict[Tuple[Any, ...], Any]] = {}
        self._write_errors: List[Tuple[str, Exception]] = []

    def _record_write_error(self, op_name: str, exc: Exception) -> None:
        self._write_errors.append((op_name, exc))

    async def get_user_data(self) -> Dict[int, Dict[str, Any]]:
        # Demand-loaded via refresh_user_data to avoid scanning every user on cold start.
        return {}

    async def get_chat_data(self) -> Dict[int, Dict[str, Any]]:
        return {}

    async def get_bot_data(self) -> Dict[str, Any]:
        return {}

    async def get_callback_data(self) -> Optional[Any]:
        return None

    async def get_conversations(self, name: str) -> MutableMapping[Tuple[Any, ...], Any]:
        doc_id = f"conv_{name}"
        try:
            doc = self.repo.get_bot_state(doc_id)
            if doc and isinstance(doc.get("entries_json"), str):
                raw_map = json.loads(doc["entries_json"])
                decoded = {_decode_conv_key(k): v for k, v in raw_map.items()}
                self._conversations[name] = decoded
                return dict(decoded)
        except Exception as exc:
            logger.warning("Failed to load conversation state for '%s': %s", name, exc)
        self._conversations[name] = {}
        return {}

    async def update_conversation(
        self, name: str, key: Tuple[Any, ...], new_state: Optional[object]
    ) -> None:
        conv_map = self._conversations.setdefault(name, {})
        prev_exists = key in conv_map
        prev_val = conv_map.get(key)
        if new_state is None:
            if not prev_exists:
                return
        else:
            if prev_exists and prev_val == new_state:
                return

        doc_id = f"conv_{name}"
        encoded_key = _encode_conv_key(key)
        try:
            if hasattr(self.repo, "update_bot_conversation_entry"):
                updated_raw = self.repo.update_bot_conversation_entry(
                    doc_id, encoded_key, new_state
                )
                if isinstance(updated_raw, dict):
                    self._conversations[name] = {
                        _decode_conv_key(k): v for k, v in updated_raw.items()
                    }
                elif new_state is None:
                    conv_map.pop(key, None)
                else:
                    conv_map[key] = new_state
            else:
                staged = dict(conv_map)
                if new_state is None:
                    staged.pop(key, None)
                else:
                    staged[key] = new_state
                if not staged:
                    self.repo.delete_bot_state(doc_id)
                else:
                    encoded = {_encode_conv_key(k): v for k, v in staged.items()}
                    self.repo.set_bot_state(
                        doc_id,
                        {"entries_json": json.dumps(encoded, default=str, separators=(",", ":"))},
                    )
                self._conversations[name] = staged
        except Exception as exc:
            logger.error("Failed to persist conversation '%s': %s", name, type(exc).__name__)
            self._record_write_error("update_conversation", exc)
            raise

    async def _refresh_scoped_data(
        self, prefix: str, entity_id: int, target_dict: Dict[str, Any], cache: Dict[int, str]
    ) -> None:
        try:
            doc = self.repo.get_bot_state(f"{prefix}_{int(entity_id)}")
            if doc and isinstance(doc.get("data_json"), str):
                raw_json = doc["data_json"]
                loaded = json.loads(raw_json)
                if isinstance(loaded, dict):
                    target_dict.clear()
                    target_dict.update(loaded)
                    cache[int(entity_id)] = raw_json
        except Exception as exc:
            logger.warning("Failed refreshing %s state for %s: %s", prefix, entity_id, exc)

    async def _update_scoped_data(
        self, prefix: str, entity_id: int, data: Dict[str, Any], cache: Dict[int, str]
    ) -> None:
        uid = int(entity_id)
        try:
            if not data:
                if uid in cache:
                    self.repo.delete_bot_state(f"{prefix}_{uid}")
                    cache.pop(uid, None)
                return
            serialized = json.dumps(data, sort_keys=True, default=str, separators=(",", ":"))
            if cache.get(uid) == serialized:
                return
            self.repo.set_bot_state(f"{prefix}_{uid}", {"data_json": serialized})
            cache[uid] = serialized
        except Exception as exc:
            logger.error("Failed updating %s state for %s: %s", prefix, entity_id, type(exc).__name__)
            self._record_write_error(f"update_{prefix}_data", exc)
            raise

    async def _drop_scoped_data(
        self, prefix: str, entity_id: int, cache: Dict[int, str]
    ) -> None:
        uid = int(entity_id)
        try:
            self.repo.delete_bot_state(f"{prefix}_{uid}")
            cache.pop(uid, None)
        except Exception as exc:
            logger.error("Failed dropping %s state for %s: %s", prefix, entity_id, type(exc).__name__)
            self._record_write_error(f"drop_{prefix}_data", exc)
            raise

    async def update_user_data(self, user_id: int, data: Dict[str, Any]) -> None:
        await self._update_scoped_data("user", user_id, data, self._user_cache)

    async def update_chat_data(self, chat_id: int, data: Dict[str, Any]) -> None:
        await self._update_scoped_data("chat", chat_id, data, self._chat_cache)

    async def update_bot_data(self, data: Dict[str, Any]) -> None:
        return None

    async def update_callback_data(self, data: Any) -> None:
        return None

    async def drop_chat_data(self, chat_id: int) -> None:
        await self._drop_scoped_data("chat", chat_id, self._chat_cache)

    async def drop_user_data(self, user_id: int) -> None:
        await self._drop_scoped_data("user", user_id, self._user_cache)

    async def refresh_user_data(self, user_id: int, user_data: Dict[str, Any]) -> None:
        await self._refresh_scoped_data("user", user_id, user_data, self._user_cache)

    async def refresh_chat_data(self, chat_id: int, chat_data: Dict[str, Any]) -> None:
        await self._refresh_scoped_data("chat", chat_id, chat_data, self._chat_cache)

    async def refresh_bot_data(self, bot_data: Dict[str, Any]) -> None:
        return None

    async def flush(self) -> None:
        """Raises if any persistence write failed during the update cycle."""
        if self._write_errors:
            errors = list(self._write_errors)
            self._write_errors.clear()
            first_op, first_exc = errors[0]
            raise RuntimeError(
                f"Firestore persistence write failed during {first_op}: {type(first_exc).__name__}"
            ) from first_exc

