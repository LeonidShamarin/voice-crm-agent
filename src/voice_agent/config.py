# Copyright (c) 2026 Leonid Shamarin. All rights reserved. Use needs permission, see LICENSE.
"""Settings: secrets and addresses from the environment, behaviour from a profile file."""

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]
GEMINI_KEYS = ("GEMINI_API_KEY", "GEMINI_API_KEY_2", "GEMINI_API_KEY_3")
GROQ_KEYS = ("GROQ_API_KEY", "GROQ_API_KEY_2")


@dataclass
class Settings:
    title: str = "Voice CRM Agent"
    languages: tuple[str, ...] = ("en",)
    default_country_code: str = ""
    crm_url: str = "http://localhost:18089/"
    crm_link: str = ""  # where the user can open the CRM in a browser
    crm_username: str = ""
    crm_password: str = field(default="", repr=False)
    gemini_models: tuple[str, ...] = ("gemini-4-live", "gemini-live-1")
    gemini_keys: tuple[str, ...] = field(default=(), repr=False)
    groq_keys: tuple[str, ...] = field(default=(), repr=False)
    access_code: str = field(default="", repr=False)
    public_origin: str = ""
    session_limit_s: int = 600
    idle_limit_s: int = 110
    sessions_per_day: int = 60


def _add_file(env: dict[str, str], path: Path) -> None:
    if path.is_file():
        for k, v in dotenv_values(path).items():
            if v:
                env.setdefault(k, v)


def load_settings() -> Settings:
    env = dict(os.environ)
    _add_file(env, ROOT / ".env")
    # AI_KEYS_FILE keeps keys outside the project folder on a developer machine.
    if keys := env.get("AI_KEYS_FILE"):
        _add_file(env, Path(keys))
    name = env.get("PROFILE", "portfolio")
    if not name.replace("_", "").isalnum():
        raise ValueError("PROFILE must be a plain name")
    profile = tomllib.loads((ROOT / "profiles" / f"{name}.toml").read_text(encoding="utf-8"))
    settings = Settings(**{k: tuple(v) if isinstance(v, list) else v for k, v in profile.items()})
    settings.crm_link = env.get("ESPO_LINK", settings.crm_url)
    settings.crm_url = env.get("ESPO_URL", settings.crm_url)
    if settings.crm_username:  # the public demo has no password and must not receive ours
        settings.crm_username = env.get("ESPO_USERNAME", settings.crm_username)
        settings.crm_password = env.get("ESPO_PASSWORD", "")
    settings.public_origin = env.get("PUBLIC_ORIGIN", "").rstrip("/")
    settings.access_code = env.get("ACCESS_CODE", "")
    settings.gemini_keys = tuple(env[k] for k in GEMINI_KEYS if env.get(k))
    settings.groq_keys = tuple(env[k] for k in GROQ_KEYS if env.get(k))
    return settings
