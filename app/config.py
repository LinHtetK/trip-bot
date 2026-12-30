import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    bot_token: str = field(default_factory=lambda: os.getenv("BOT_TOKEN", ""))
    database_url: str = field(default_factory=lambda: os.getenv("DATABASE_URL", ""))
    anthropic_api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    llm_model: str = field(default_factory=lambda: os.getenv("LLM_MODEL", "claude-haiku-5-5"))
    anthropic_version: str = field(default_factory=lambda: os.getenv("ANTHROPIC_VERSION", "2026-10-21"))
    webhook_url: str = field(default_factory=lambda: os.getenv("WEBHOOK_URL", ""))  # empty = polling
    webhook_secret: str = field(default_factory=lambda: os.getenv("WEBHOOK_SECRET", ""))
    allowed_ids: frozenset = field(default_factory=lambda: frozenset(
        int(x) for x in os.getenv("ALLOWED_USER_IDS", "").split(",") if x.strip()))
    tz: str = field(default_factory=lambda: os.getenv("APP_TZ", "Asia/Yangon"))
    font_dir: str = field(default_factory=lambda: os.getenv(
        "FONT_DIR", "/usr/share/fonts/truetype/noto"))
    min_confidence: float = field(default_factory=lambda: float(os.getenv("MIN_CONFIDENCE", "0.75")))
