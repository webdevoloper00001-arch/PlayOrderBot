"""
Configuration module for PlayOrderBot.

Loads environment variables safely via python-dotenv, validates required values,
and exposes strongly typed configuration settings.
Credentials and secrets are strictly protected from accidental logging.
"""

from dataclasses import dataclass, field
import logging
import os
from pathlib import Path
from typing import Set
from dotenv import load_dotenv

logger = logging.getLogger("PlayOrderBot.Config")


@dataclass(frozen=True)
class AppConfig:
    """Strongly-typed application configuration."""
    bot_token: str
    admin_ids: Set[int] = field(default_factory=set)
    port: int = 8080
    base_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parent)
    google_service_account_path: Path = field(default_factory=lambda: Path("secrets/google-service-account.json"))
    owned_package_names: Set[str] = field(default_factory=set)
    allowed_product_skus: Set[str] = field(default_factory=set)
    google_play_auto_verify: bool = True
    data_dir: Path = field(init=False)
    database_path: Path = field(init=False)
    evidence_dir: Path = field(init=False)
    default_reward_bdt_paisa: int = 6000  # 60.00 BDT
    min_payout_bdt_paisa: int = 30000     # 300.00 BDT
    default_usd_bdt_rate: float = 60.0    # 1 USD = 60 BDT
    default_language: str = "bn"          # Default UI language: 'bn' or 'en'

    def __post_init__(self) -> None:
        object.__setattr__(self, "data_dir", self.base_dir / "data")
        object.__setattr__(self, "database_path", self.data_dir / "playorderbot.db")
        object.__setattr__(self, "evidence_dir", self.data_dir / "evidence")

    def is_admin(self, telegram_id: int) -> bool:
        """Check if a given numeric Telegram ID belongs to an administrator."""
        return telegram_id in self.admin_ids

    def ensure_directories(self) -> None:
        """Create runtime data directories safely if they do not exist."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.evidence_dir.mkdir(parents=True, exist_ok=True)


def parse_admin_ids(raw_admin_ids: str) -> Set[int]:
    """Parse comma-separated Telegram numeric user IDs safely."""
    admin_ids: Set[int] = set()
    if not raw_admin_ids:
        return admin_ids

    for item in raw_admin_ids.split(","):
        cleaned = item.strip()
        if not cleaned:
            continue
        try:
            admin_ids.add(int(cleaned))
        except ValueError:
            logger.warning("Invalid admin ID encountered and skipped: %s", cleaned)
    return admin_ids


def load_config(env_path: Path | None = None) -> AppConfig:
    """
    Load and validate configuration from .env file.
    Does not print or leak credentials to logs.
    """
    if env_path is not None:
        load_dotenv(dotenv_path=env_path, override=True)
    else:
        load_dotenv(override=True)

    bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    if not bot_token:
        raise ValueError("Configuration Error: TELEGRAM_BOT_TOKEN is missing or empty in environment.")

    raw_admins = os.getenv("TELEGRAM_ADMIN_IDS", "")
    admin_ids = parse_admin_ids(raw_admins)

    try:
        reward_paisa = int(os.getenv("DEFAULT_REWARD_BDT_PAISA", "6000"))
    except ValueError:
        reward_paisa = 6000

    try:
        min_payout = int(os.getenv("MIN_PAYOUT_BDT_PAISA", "30000"))
    except ValueError:
        min_payout = 30000

    try:
        usd_rate = float(os.getenv("DEFAULT_USD_BDT_RATE", "60.0"))
    except ValueError:
        usd_rate = 60.0

    default_lang = os.getenv("DEFAULT_LANGUAGE", "bn").strip().lower()
    if default_lang not in ("bn", "en"):
        default_lang = "bn"

    raw_port = os.getenv("PORT", "8080").strip()
    try:
        port = int(raw_port)
        if not (1 <= port <= 65535):
            logger.warning("PORT '%s' is out of valid range (1-65535). Falling back to 8080.", raw_port)
            port = 8080
    except ValueError:
        logger.warning("Invalid PORT '%s'. Falling back to 8080.", raw_port)
        port = 8080

    # Google Play Service Account & Package Configuration
    g_account_file = os.getenv("GOOGLE_SERVICE_ACCOUNT_FILE") or os.getenv("GOOGLE_APPLICATION_CREDENTIALS") or "secrets/google-service-account.json"
    g_account_path = Path(g_account_file)

    raw_owned = os.getenv("GOOGLE_PLAY_OWNED_PACKAGES", "com.imagefiletoolkit.image_file_toolkit").strip()
    owned_packages = {p.strip() for p in raw_owned.split(",") if p.strip()}

    raw_skus = os.getenv("GOOGLE_PLAY_ALLOWED_SKUS", "").strip()
    allowed_skus = {s.strip() for s in raw_skus.split(",") if s.strip()}

    auto_verify_raw = os.getenv("GOOGLE_PLAY_AUTO_VERIFY", "true").strip().lower()
    auto_verify = auto_verify_raw not in ("false", "0", "no", "off")

    return AppConfig(
        bot_token=bot_token,
        admin_ids=admin_ids,
        port=port,
        google_service_account_path=g_account_path,
        owned_package_names=owned_packages,
        allowed_product_skus=allowed_skus,
        google_play_auto_verify=auto_verify,
        default_reward_bdt_paisa=reward_paisa,
        min_payout_bdt_paisa=min_payout,
        default_usd_bdt_rate=usd_rate,
        default_language=default_lang,
    )

