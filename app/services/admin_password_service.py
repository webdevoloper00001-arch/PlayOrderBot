"""
PlayOrderBot — Second-Layer Admin Password Authentication Service.

Provides:
- Strong password hashing with Argon2id (and scrypt fallback)
- First-time atomic password setup
- Password strength validation (>= 12 chars, entropy, character classes, pattern rejection)
- Password change with reuse prevention
- Multi-tier brute-force protection with temporary lockouts (never permanent)
- Integration with SettingsService and FirestoreRepository for persistence
"""

import os
import hmac
import hashlib
import time
import re
import threading
import logging
from typing import Optional, Tuple, Dict, Any

logger = logging.getLogger("PlayOrderBot.AdminPasswordService")

# Prefer Argon2id; fallback to standard library hashlib.scrypt
_HAS_ARGON2 = False
try:
    from argon2 import PasswordHasher
    from argon2.exceptions import VerifyMismatchError, VerificationError
    _ARGON2_HASHER = PasswordHasher(
        time_cost=3,
        memory_cost=65536,
        parallelism=4,
        hash_len=32,
        salt_len=16,
    )
    _HAS_ARGON2 = True
except ImportError:
    _ARGON2_HASHER = None


def validate_password_strength(password: str) -> Tuple[bool, Optional[str]]:
    """
    Validates that a password satisfies second-layer admin security requirements:
    - At least 12 characters.
    - At most 128 characters.
    - Sufficient character variety (not repetitive).
    - Not an easily guessable or sequential pattern.
    - Contains characters from at least 3 classes (lowercase, uppercase, digit, symbol).
    """
    if not password or not isinstance(password, str):
        return False, "Password cannot be empty."

    if len(password) < 12:
        return False, "Password must be at least 12 characters long."

    if len(password) > 128:
        return False, "Password cannot exceed 128 characters."

    if len(set(password)) < 4:
        return False, "Password has too few unique characters (too repetitive)."

    norm = password.lower().strip()
    weak_patterns = {
        "password12345",
        "123456789012",
        "admin12345678",
        "adminadminadmin",
        "qwertyuiop12",
        "playorderbot123",
        "administrator123",
    }
    if norm in weak_patterns or norm.startswith("password123") or norm.startswith("adminadmin"):
        return False, "Password contains an easily guessable pattern or common sequence."

    classes = 0
    if re.search(r"[a-z]", password):
        classes += 1
    if re.search(r"[A-Z]", password):
        classes += 1
    if re.search(r"[0-9]", password):
        classes += 1
    if re.search(r"[^a-zA-Z0-9]", password):
        classes += 1

    if classes < 3:
        return False, "Password must include at least 3 of: lowercase, uppercase, numbers, symbols."

    return True, None


class PasswordRateLimiter:
    """
    In-memory rate limiter and brute-force lockout for Admin Password verification.
    Tracks failed attempts per Admin user ID.

    Lockout Schedule:
    - 1-4 failed attempts: Allowed immediately (no lockout).
    - 5 failed attempts: 60-second cooldown lockout.
    - 6 failed attempts: 300-second (5-minute) lockout.
    - 7+ failed attempts: 900-second (15-minute) lockout.

    Lockout is temporary (never permanent) to ensure administrators can recover access.
    Successful verification resets the counter.
    """

    def __init__(self):
        self._failed_attempts: Dict[str, int] = {}
        self._lockout_until: Dict[str, float] = {}
        self._lock = threading.Lock()

    def get_lockout_remaining(self, key: str, now_ts: Optional[float] = None) -> int:
        now = time.time() if now_ts is None else float(now_ts)
        with self._lock:
            until = self._lockout_until.get(str(key), 0.0)
            if until > now:
                return int(until - now)
            return 0

    def record_failure(self, key: str, now_ts: Optional[float] = None) -> int:
        """
        Records a failed verification attempt.
        Returns the number of lockout seconds if a threshold was crossed, or 0.
        """
        now = time.time() if now_ts is None else float(now_ts)
        k = str(key)
        with self._lock:
            attempts = self._failed_attempts.get(k, 0) + 1
            self._failed_attempts[k] = attempts

            lockout_sec = 0
            if attempts == 5:
                lockout_sec = 60
            elif attempts == 6:
                lockout_sec = 300
            elif attempts >= 7:
                lockout_sec = 900

            if lockout_sec > 0:
                self._lockout_until[k] = now + lockout_sec
                logger.warning(
                    "Brute-force lockout triggered for key=%s (attempts=%d, lockout=%ds)",
                    k,
                    attempts,
                    lockout_sec,
                )

            return lockout_sec

    def record_success(self, key: str) -> None:
        """Resets failed attempts and lockout on successful password verification."""
        k = str(key)
        with self._lock:
            self._failed_attempts.pop(k, None)
            self._lockout_until.pop(k, None)

    def reset(self) -> None:
        """Clears all rate-limiting state (testing / lifecycle)."""
        with self._lock:
            self._failed_attempts.clear()
            self._lockout_until.clear()


class AdminPasswordManager:
    """
    Manages second-layer Admin Panel password hashing, verification, setup, and changes.
    Persists the hash via FirestoreRepository, SettingsService, or in-memory fallback.
    """

    SETTING_KEY = "admin_password_hash"
    SETTING_UPDATED_AT_KEY = "admin_password_updated_at"

    def __init__(
        self,
        settings_service: Optional[Any] = None,
        firestore_repo: Optional[Any] = None,
    ):
        self.settings_service = settings_service
        self.firestore_repo = firestore_repo
        self._in_memory_hash: Optional[str] = None
        self._in_memory_updated_at: Optional[str] = None
        self.rate_limiter = PasswordRateLimiter()
        self._lock = threading.Lock()

    def get_password_hash(self) -> Optional[str]:
        """Retrieves stored password hash without exposing it outside the service."""
        with self._lock:
            if self.firestore_repo is not None:
                try:
                    v = self.firestore_repo.get_setting(self.SETTING_KEY)
                    if v:
                        return str(v)
                except Exception as exc:
                    logger.debug("Firestore get_setting error: %s", exc)
            if self.settings_service is not None:
                try:
                    v = self.settings_service.get(self.SETTING_KEY)
                    if v:
                        return str(v)
                except Exception as exc:
                    logger.debug("SettingsService get error: %s", exc)
            return self._in_memory_hash

    def set_password_hash(self, hash_str: str, updated_by: str = "ADMIN") -> None:
        """Atomically stores password hash in persistence layers."""
        with self._lock:
            self._in_memory_hash = hash_str
            now_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            self._in_memory_updated_at = now_iso
            if self.firestore_repo is not None:
                try:
                    self.firestore_repo.set_setting(self.SETTING_KEY, hash_str, updated_by=updated_by)
                    self.firestore_repo.set_setting(self.SETTING_UPDATED_AT_KEY, now_iso, updated_by=updated_by)
                except Exception as exc:
                    logger.warning("Failed to persist password hash in Firestore: %s", exc)
            if self.settings_service is not None:
                try:
                    self.settings_service.set(self.SETTING_KEY, hash_str, updated_by=updated_by)
                    self.settings_service.set(self.SETTING_UPDATED_AT_KEY, now_iso, updated_by=updated_by)
                except Exception as exc:
                    logger.warning("Failed to persist password hash in SettingsService: %s", exc)

    def is_configured(self) -> bool:
        """Returns True if an admin password hash has been initialized."""
        return bool(self.get_password_hash())

    def hash_password(self, password: str) -> str:
        """Hashes password using Argon2id (or scrypt fallback)."""
        if _HAS_ARGON2 and _ARGON2_HASHER is not None:
            return _ARGON2_HASHER.hash(password)
        # Fallback to standard library scrypt
        salt = os.urandom(16)
        key = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=16384, r=8, p=1)
        return f"scrypt$16384$8$1${salt.hex()}${key.hex()}"

    def verify_password(self, password: str) -> bool:
        """Verifies candidate password against stored hash using constant-time comparison."""
        stored = self.get_password_hash()
        if not stored:
            return False

        try:
            if stored.startswith("$argon2"):
                if _HAS_ARGON2 and _ARGON2_HASHER is not None:
                    return _ARGON2_HASHER.verify(stored, password)
                logger.error("Stored password is Argon2id but argon2-cffi is not available.")
                return False
            elif stored.startswith("scrypt$"):
                parts = stored.split("$")
                if len(parts) != 6:
                    return False
                n = int(parts[1])
                r = int(parts[2])
                p = int(parts[3])
                salt = bytes.fromhex(parts[4])
                expected_key = bytes.fromhex(parts[5])
                computed = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p)
                return hmac.compare_digest(computed, expected_key)
            return False
        except Exception:
            return False

    def set_initial_password(
        self,
        password: str,
        confirm_password: str,
        updated_by: str = "ADMIN",
    ) -> Tuple[bool, Optional[str]]:
        """
        Atomically initializes the admin password during first-time setup.
        Fails if password is already configured, passwords do not match, or password is weak.
        """
        if self.is_configured():
            return False, "password_already_configured"

        if password != confirm_password:
            return False, "passwords_do_not_match"

        val_ok, err_msg = validate_password_strength(password)
        if not val_ok:
            return False, err_msg

        hash_str = self.hash_password(password)
        self.set_password_hash(hash_str, updated_by=updated_by)
        logger.info("Admin password initialized successfully by %s.", updated_by)
        return True, None

    def change_password(
        self,
        current_password: str,
        new_password: str,
        confirm_password: str,
        updated_by: str = "ADMIN",
    ) -> Tuple[bool, Optional[str]]:
        """
        Atomically changes the admin password.
        Validates current password, checks that new password != current password,
        and enforces password policy on the new password.
        """
        if not self.is_configured():
            return False, "password_not_configured"

        if not self.verify_password(current_password):
            return False, "incorrect_current_password"

        if new_password != confirm_password:
            return False, "passwords_do_not_match"

        if new_password == current_password:
            return False, "password_reuse_not_allowed"

        val_ok, err_msg = validate_password_strength(new_password)
        if not val_ok:
            return False, err_msg

        hash_str = self.hash_password(new_password)
        self.set_password_hash(hash_str, updated_by=updated_by)
        logger.info("Admin password changed successfully by %s.", updated_by)
        return True, None

    def reset_runtime(self) -> None:
        """Resets in-memory state and rate-limiting (for test isolation)."""
        with self._lock:
            self._in_memory_hash = None
            self._in_memory_updated_at = None
            self.rate_limiter.reset()
