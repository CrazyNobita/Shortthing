#!/usr/bin/env python3
"""
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  ShortnerBypass — Fast Single-File Telegram Auto Bypass Bot
  - Multi-Target Engine: 3 Bypass Bots (DM) + 2 Bypass Groups
  - Styled Telegram Buttons (primary / success / danger) + Auto-Fallback
  - Admin-Only Phone Number StringSession Generator (OTP + 2FA)
  - Dedicated Logs Channel Support (permanent logs)
  - 5-Minute Auto-Delete on All User/Bot Chat Messages
  - BotifyHost Compatible (Zero Flask / Zero Cloudflare Needed)
  Powered by ProviderBotz
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
from __future__ import annotations

import asyncio
import base64
import html
import ipaddress
import json
import logging
import os
import random
import re
import secrets
import signal
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Deque, Dict, List, Optional, Set, Tuple, Union
from urllib.parse import parse_qs, unquote, urlparse

# ══════════════════════════════════════════════════════════════
#  OPTIONAL DEPENDENCIES (SAFE IMPORT FOR BOTIFYHOST)
# ══════════════════════════════════════════════════════════════
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def load_dotenv_safe(env_filename: str = ".env") -> None:
    """Loads KEY=VALUE pairs from .env without failing if python-dotenv is missing."""
    path = os.path.join(BASE_DIR, env_filename)
    if not os.path.exists(path):
        return
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip("'\"")
                if k and k not in os.environ:
                    os.environ[k] = v
    except Exception:
        pass


try:
    from dotenv import load_dotenv

    load_dotenv(os.path.join(BASE_DIR, ".env"))
except Exception:
    load_dotenv_safe()

try:
    import aiohttp
except ImportError:
    aiohttp = None

try:
    from telethon import TelegramClient, events, utils as tl_utils
    from telethon.errors import (
        AuthKeyDuplicatedError,
        AuthKeyUnregisteredError,
        FloodWaitError,
        PeerFloodError,
        PhoneCodeExpiredError,
        PhoneCodeInvalidError,
        PhoneNumberInvalidError,
        SecurityError,
        SessionPasswordNeededError,
        SessionRevokedError,
        UserDeactivatedBanError,
    )
    from telethon.sessions import StringSession
    from telethon.tl.types import MessageEntityUrl

    HAS_TELETHON = True
except ImportError:
    HAS_TELETHON = False
    TelegramClient = None  # type: ignore
    events = None  # type: ignore
    tl_utils = None  # type: ignore
    StringSession = None  # type: ignore
    MessageEntityUrl = None  # type: ignore

    class AuthKeyDuplicatedError(Exception):
        pass

    class AuthKeyUnregisteredError(Exception):
        pass

    class SessionRevokedError(Exception):
        pass

    class SessionPasswordNeededError(Exception):
        pass

    class SecurityError(Exception):
        pass

    class PeerFloodError(Exception):
        pass

    class UserDeactivatedBanError(Exception):
        pass

    class PhoneNumberInvalidError(Exception):
        pass

    class PhoneCodeInvalidError(Exception):
        pass

    class PhoneCodeExpiredError(Exception):
        pass

    class FloodWaitError(Exception):
        seconds = 30


# ══════════════════════════════════════════════════════════════
#  FILE HELPERS
# ══════════════════════════════════════════════════════════════
def read_file_safe(filename: str, default: str = "") -> str:
    path = os.path.realpath(os.path.join(BASE_DIR, filename))
    if not path.startswith(os.path.realpath(BASE_DIR) + os.sep):
        return default
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return f.read().strip()
        except Exception:
            pass
    return default


def write_file_safe(filename: str, content: str) -> None:
    path = os.path.realpath(os.path.join(BASE_DIR, filename))
    if not path.startswith(os.path.realpath(BASE_DIR) + os.sep):
        return
    try:
        with open(path, "w", encoding="utf-8") as f:
            f.write(content.strip())
        if filename in ("session.txt", "token.txt"):
            try:
                os.chmod(path, 0o600)
            except Exception:
                pass
    except Exception as exc:
        logger.warning(f"Could not write {filename}: {exc}")


def _parse_int(raw: Optional[str], default: Optional[int] = None) -> Optional[int]:
    if raw is None:
        return default
    cleaned = str(raw).strip()
    if cleaned.lstrip("-").isdigit():
        try:
            return int(cleaned)
        except ValueError:
            return default
    return default


def _parse_chat_target(raw: Optional[str]) -> Optional[Union[int, str]]:
    val = (raw or "").strip()
    if not val:
        return None
    if val.lstrip("-").isdigit():
        try:
            return int(val)
        except ValueError:
            return None
    return val


def _parse_admin_ids() -> Set[int]:
    """Collects all authorized Admin IDs from OWNER_ID and ADMIN_IDS (fail-closed if empty)."""
    ids: Set[int] = set()
    owner_val = _parse_int(os.environ.get("OWNER_ID"))
    if owner_val is not None:
        ids.add(owner_val)
    raw_admins = os.environ.get("ADMIN_IDS", "")
    for part in raw_admins.split(","):
        parsed = _parse_int(part)
        if parsed is not None:
            ids.add(parsed)
    return ids


# ══════════════════════════════════════════════════════════════
#  ALL CONFIGURATION (CONFIGURE VIA .env / BOTIFYHOST ENV VARS)
# ══════════════════════════════════════════════════════════════
VERSION = "5.1.0"

# 1. Telegram Bot Credentials (from @BotFather)
BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip() or read_file_safe("token.txt")
BOT_USERNAME = os.environ.get("BOT_USERNAME", "TheLinkzoBot").strip().lstrip("@")
OWNER_ID: Optional[int] = _parse_int(os.environ.get("OWNER_ID"))
ADMIN_IDS: Set[int] = _parse_admin_ids()
DEVELOPER = os.environ.get("DEVELOPER", "@ProviderBotz").strip()
FSUB_CHANNEL = os.environ.get("FSUB_CHANNEL", "@ProviderBotz").strip()
START_IMAGE_URL = os.environ.get("START_IMAGE_URL", "").strip()

# 2. Dedicated Logs Channel Support (e.g., -1001234567890 or @mylogschannel)
# Falls back to OWNER_ID if LOGS_CHANNEL_ID is not set
LOGS_CHANNEL_ID: Optional[Union[int, str]] = (
    _parse_chat_target(os.environ.get("LOGS_CHANNEL_ID") or os.environ.get("LOG_CHANNEL"))
    or OWNER_ID
)

# 3. Telethon Userbot Credentials (from my.telegram.org)
TELEGRAM_API_ID: Optional[int] = _parse_int(os.environ.get("TELEGRAM_API_ID"))
TELEGRAM_API_HASH = os.environ.get("TELEGRAM_API_HASH", "").strip()
TELEGRAM_SESSION = read_file_safe("session.txt") or os.environ.get("TELEGRAM_SESSION", "").strip()

# Real Mobile Device Fingerprint (shown in Telegram Active Sessions)
DEVICE_MODEL = os.environ.get("DEVICE_MODEL", "Samsung Galaxy S24 Ultra").strip()
SYSTEM_VERSION = os.environ.get("SYSTEM_VERSION", "Android 14 (SDK 34)").strip()
APP_VERSION = os.environ.get("APP_VERSION", "11.4.2").strip()
LANG_CODE = os.environ.get("LANG_CODE", "en").strip()
SYSTEM_LANG_CODE = os.environ.get("SYSTEM_LANG_CODE", "en-US").strip()

# 4. Multiple Bypass Targets: 3 Bots (Private DM) + 2 Groups
BYPASS_BOT_1 = (
    os.environ.get("BYPASS_BOT_1")
    or os.environ.get("ENGINE_FAST_BOT")
    or os.environ.get("ALEX_BOT_USERNAME")
    or "@alexbypassbot"
).strip()
BYPASS_BOT_2 = (
    os.environ.get("BYPASS_BOT_2")
    or os.environ.get("ENGINE_CORE_BOT")
    or os.environ.get("DZHQ_BOT_USERNAME")
    or "@DZHQ_BypassBot"
).strip()
BYPASS_BOT_3 = os.environ.get("BYPASS_BOT_3", "").strip()

BYPASS_GROUP_1 = (
    os.environ.get("BYPASS_GROUP_1")
    or os.environ.get("ENGINE_CORE_GROUP")
    or os.environ.get("DZHQ_GROUP")
    or ""
).strip()
BYPASS_GROUP_2 = os.environ.get("BYPASS_GROUP_2", "").strip()
GROUP_BYPASS_CMD = os.environ.get("GROUP_BYPASS_CMD", "/b").strip() or "/b"

# 5. Timers, Rate Limits & Telegram Account Safety Shield
AUTO_DELETE_SECONDS: int = _parse_int(os.environ.get("AUTO_DELETE_SECONDS"), 120) or 120  # 2 minutes for bypass messages
MAX_BYPASS_TIMEOUT_SEC: int = _parse_int(os.environ.get("MAX_BYPASS_TIMEOUT_SEC"), 90) or 90
RATE_LIMIT_SECONDS: int = _parse_int(os.environ.get("RATE_LIMIT_SECONDS"), 4) or 4

# Account Anti-Ban / Anti-Flood Safety Guards (protects your Telethon account)
USERBOT_MIN_DELAY_SEC: float = max(1.5, float(os.environ.get("USERBOT_MIN_DELAY_SEC", "2.5") or 2.5))
USERBOT_CHAT_COOLDOWN_SEC: float = max(2.0, float(os.environ.get("USERBOT_CHAT_COOLDOWN_SEC", "3.5") or 3.5))
USERBOT_MAX_PER_MIN: int = _parse_int(os.environ.get("USERBOT_MAX_PER_MIN"), 12) or 12
USERBOT_MAX_PER_HOUR: int = _parse_int(os.environ.get("USERBOT_MAX_PER_HOUR"), 180) or 180
PER_TARGET_WAIT_SEC: int = _parse_int(os.environ.get("PER_TARGET_WAIT_SEC"), 20) or 20
BYPASS_CACHE_TTL_SEC: int = _parse_int(os.environ.get("BYPASS_CACHE_TTL_SEC"), 1800) or 1800  # 30 min
PEER_FLOOD_COOLDOWN_SEC: int = _parse_int(os.environ.get("PEER_FLOOD_COOLDOWN_SEC"), 1800) or 1800  # 30 min

# 6. BotifyHost / Hosting Health Probe (optional lightweight stdlib server)
ENABLE_HEALTH_SERVER = os.environ.get("ENABLE_HEALTH_SERVER", "true").strip().lower() in ("1", "true", "yes")
HEALTH_PORT: int = _parse_int(os.environ.get("PORT"), 8080) or 8080


def get_configured_bots() -> List[str]:
    """Returns up to 3 configured bypass bot usernames (deduplicated)."""
    result: List[str] = []
    seen: Set[str] = set()
    for raw in (BYPASS_BOT_1, BYPASS_BOT_2, BYPASS_BOT_3):
        val = (raw or "").strip()
        if val and val.lower() not in seen:
            seen.add(val.lower())
            result.append(val)
    return result[:3]


def get_configured_groups() -> List[Union[int, str]]:
    """Returns up to 2 configured bypass groups (ID or @username, deduplicated)."""
    result: List[Union[int, str]] = []
    seen: Set[str] = set()
    for raw in (BYPASS_GROUP_1, BYPASS_GROUP_2):
        parsed = _parse_chat_target(raw)
        if parsed is not None:
            key = str(parsed).lower()
            if key not in seen:
                seen.add(key)
                result.append(parsed)
    return result[:2]


# ══════════════════════════════════════════════════════════════
#  LOGGING, TYPOGRAPHY & USER TRACKING
# ══════════════════════════════════════════════════════════════
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("ShortnerBypass")

SMALL_CAPS = {
    "a": "ᴀ", "b": "ʙ", "c": "ᴄ", "d": "ᴅ", "e": "ᴇ", "f": "ꜰ", "g": "ɢ",
    "h": "ʜ", "i": "ɪ", "j": "ᴊ", "k": "ᴋ", "l": "ʟ", "m": "ᴍ", "n": "ɴ",
    "o": "ᴏ", "p": "ᴩ", "q": "ǫ", "r": "ʀ", "s": "ꜱ", "t": "ᴛ", "u": "ᴜ",
    "v": "ᴠ", "w": "ᴡ", "x": "x", "y": "ʏ", "z": "ᴢ",
}


def to_small_caps(text: str) -> str:
    return "".join(SMALL_CAPS.get(c.lower(), c) if c.isalpha() else c for c in text)


_REGISTERED_USERS: Set[int] = set()
_USER_LAST_REQUEST: Dict[int, float] = {}


def load_registered_users() -> None:
    raw = read_file_safe("users.txt")
    for line in raw.splitlines():
        line = line.strip()
        if line.isdigit():
            _REGISTERED_USERS.add(int(line))


def register_user(user_id: Optional[int]) -> bool:
    """Registers a user ID; returns True if this is a brand-new user."""
    if not user_id or user_id in _REGISTERED_USERS:
        return False
    _REGISTERED_USERS.add(user_id)
    try:
        with open(os.path.join(BASE_DIR, "users.txt"), "a", encoding="utf-8") as f:
            f.write(f"{user_id}\n")
    except Exception:
        pass
    return True


def remove_registered_users(dead_ids: Set[int]) -> int:
    """Removes blocked/deactivated user IDs from memory and rewrites users.txt cleanly."""
    to_remove = dead_ids & _REGISTERED_USERS
    if not to_remove:
        return 0
    _REGISTERED_USERS.difference_update(to_remove)
    try:
        write_file_safe("users.txt", "\n".join(str(uid) for uid in sorted(_REGISTERED_USERS)) + ("\n" if _REGISTERED_USERS else ""))
    except Exception:
        pass
    return len(to_remove)


load_registered_users()


# ══════════════════════════════════════════════════════════════
#  URL VALIDATION, SSRF GUARD & ENGINE NAME SANITIZER
# ══════════════════════════════════════════════════════════════
PROMO_DOMAINS = {
    "youtube.com", "youtu.be",
    "facebook.com", "instagram.com", "twitter.com", "x.com", "tiktok.com",
}
TG_DOMAINS = {"t.me", "telegram.me", "telegram.dog"}


def clean_url(url: Optional[str]) -> str:
    if not url:
        return ""
    u = url.strip().strip("<>\"'`()[]{}.,;")
    return u[:-1] if u.endswith("/") else u


def is_safe_external_url(url: str) -> Tuple[bool, str]:
    """Blocks non-HTTP(S) schemes and localhost/private/metadata addresses."""
    clean = (url or "").strip()
    if not clean or len(clean) > 2048:
        return False, "Please provide a valid URL."
    try:
        parsed = urlparse(clean)
    except Exception:
        return False, "Malformed URL."
    if parsed.scheme not in ("http", "https"):
        return False, "Only http:// and https:// URLs are supported."
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return False, "URL must include a hostname."
    if host in {"localhost", "localhost.localdomain", "0.0.0.0", "metadata.google.internal"} or host.endswith((".local", ".internal")):
        return False, "Local or internal addresses are not allowed."
    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved or ip_obj.is_unspecified:
            return False, "Private or reserved IP addresses are not allowed."
        return True, clean
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
        for info in infos:
            ip_obj = ipaddress.ip_address(info[4][0])
            if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved or ip_obj.is_unspecified:
                return False, "Target host resolves to a restricted address."
    except socket.gaierror:
        pass
    except Exception:
        return False, "Could not validate target host."
    return True, clean


def _norm_url_identity(url: str) -> str:
    """Normalized host + path + query identity for comparing destination vs original URL."""
    try:
        p = urlparse(clean_url(url))
        host = (p.hostname or "").lower()
        if host.startswith("www."):
            host = host[4:]
        path = (p.path or "").rstrip("/")
        query = p.query or ""
        return f"{host}{path}?{query}" if query else f"{host}{path}"
    except Exception:
        return clean_url(url).lower().rstrip("/")


def is_valid_destination(dest: str, original: str) -> bool:
    if not dest or not dest.startswith(("http://", "https://")):
        return False
    if any(ch.isspace() for ch in dest):
        return False
    # Reject corrupted double-scheme URLs like "https://ttps://..."
    after_scheme = dest.split("://", 1)[1]
    first_seg = after_scheme.split("/", 1)[0]
    if "://" in first_seg or not first_seg or "." not in first_seg:
        return False
    try:
        parsed = urlparse(dest)
        _ = parsed.port  # Validates port syntax; raises ValueError on malformed host:port
    except ValueError:
        return False
    domain = (parsed.hostname or "").lower()
    if not domain or "." not in domain:
        return False
    if clean_url(dest).lower() == clean_url(original).lower():
        return False
    if _norm_url_identity(dest) == _norm_url_identity(original):
        return False
    if any(domain == p or domain.endswith("." + p) for p in PROMO_DOMAINS):
        return False
    # Allow Telegram FileStore / invite / message links (t.me/...?start=, t.me/+, t.me/c/, t.me/chan/123)
    # while skipping bare promo handles like t.me/alexbypassbot or t.me/channelname
    if domain in TG_DOMAINS:
        path = (parsed.path or "").strip("/")
        query = (parsed.query or "").lower()
        is_file_or_invite = (
            "start=" in query
            or path.startswith(("+", "joinchat/", "c/"))
            or ("/" in path and path.split("/")[-1].isdigit())
        )
        if not is_file_or_invite:
            return False
    return len(dest) > 10


def sanitize_engine_names(text: Optional[str]) -> str:
    """Ensures external bot/group names are never leaked in user messages."""
    if not text:
        return "ProviderBotz Engine could not resolve this link."
    res = str(text)
    dynamic_bots = [b.lstrip("@") for b in get_configured_bots() if b.lstrip("@")]
    patterns = [
        r"@?alexbypassbot", r"@?dzhq_bypassbot", r"@?dzhqbot", r"@?BypassAlexBot",
        r"@?alex_bypass_bot", r"@?DZHQBypassBot", r"\balexbypass\b", r"\bdzhq\b",
        r"Telethon Userbot",
    ] + [r"@?" + re.escape(b) for b in dynamic_bots]
    for pat in patterns:
        res = re.sub(pat, "ProviderBotz Engine", res, flags=re.IGNORECASE)
    return res


# ══════════════════════════════════════════════════════════════
#  FAST DIRECT UNSHORTENER (QUERY / BASE64 / HTTP REDIRECTS)
# ══════════════════════════════════════════════════════════════
def decode_adfly_ysmm(ysmm: str) -> Optional[str]:
    try:
        r, m = "", ""
        for i, ch in enumerate(ysmm):
            if i % 2 == 0:
                r += ch
            else:
                m = ch + m
        decoded = base64.b64decode(r + m).decode("utf-8", errors="ignore")[2:]
        if decoded.startswith(("http://", "https://")):
            return decoded
    except Exception:
        pass
    return None


def unwrap_query_and_base64(target_url: str) -> Optional[str]:
    try:
        parsed = urlparse(target_url)
        qs = parse_qs(parsed.query)
        for key in ("dest", "url", "target", "link", "destination", "r", "goto", "u", "redirect", "out", "next", "to", "go"):
            if key in qs and qs[key]:
                raw = qs[key][0].strip()
                cand = unquote(raw)
                if is_valid_destination(cand, target_url):
                    return cand
                try:
                    san = raw.replace("-", "+").replace("_", "/")
                    pad = "=" * ((4 - (len(san) % 4)) % 4)
                    b64 = base64.b64decode(san + pad).decode("utf-8", errors="ignore").strip()
                    if is_valid_destination(b64, target_url):
                        return b64
                except Exception:
                    pass
    except Exception:
        pass
    return None


def sync_direct_bypass(target_url: str) -> Optional[str]:
    if not is_safe_external_url(target_url)[0]:
        return None
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0 Safari/537.36"}

    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    opener = urllib.request.build_opener(NoRedirect)
    curr = target_url
    for _ in range(8):
        if not is_safe_external_url(curr)[0]:
            break
        try:
            req = urllib.request.Request(curr, headers=headers, method="GET")
            with opener.open(req, timeout=4) as resp:
                if getattr(resp, "status", 200) == 200:
                    body = resp.read(65536).decode("utf-8", errors="ignore")
                    m_ysmm = re.search(r"var\s+ysmm\s*=\s*['\"]([^'\"]+)['\"]", body, re.I)
                    if m_ysmm:
                        dec = decode_adfly_ysmm(m_ysmm.group(1))
                        if dec and is_valid_destination(dec, target_url):
                            return dec
                    m_meta = re.search(r'<meta[^>]*http-equiv=["\']?refresh["\']?[^>]*content=["\']?[0-9]*;\s*url=([^"\'>]+)', body, re.I)
                    if m_meta:
                        curr = urllib.parse.urljoin(curr, m_meta.group(1).strip())
                        continue
                    m_js = re.search(r'window\.location\.(?:href|replace)\s*=\s*["\'](https?://[^"\']+)["\']', body, re.I)
                    if m_js:
                        curr = m_js.group(1).strip()
                        continue
                break
        except urllib.error.HTTPError as e:
            if e.code in (301, 302, 303, 307, 308) and "Location" in e.headers:
                curr = urllib.parse.urljoin(curr, e.headers["Location"])
            else:
                break
        except Exception:
            break
    if curr != target_url and is_valid_destination(curr, target_url):
        orig_host = (urlparse(target_url).hostname or "").lower()
        curr_host = (urlparse(curr).hostname or "").lower()
        # Only treat as resolved if we actually left the shortener's own domain
        if curr_host and curr_host != orig_host:
            return curr
    return None


async def fast_direct_bypass(target_url: str) -> Optional[str]:
    if not is_safe_external_url(target_url)[0]:
        return None
    q_cand = unwrap_query_and_base64(target_url)
    if q_cand and is_valid_destination(q_cand, target_url):
        return q_cand
    try:
        return await asyncio.to_thread(sync_direct_bypass, target_url)
    except Exception:
        return None


# ══════════════════════════════════════════════════════════════
#  FAST MULTI-TARGET ENGINE (3 BOTS + 2 GROUPS)
# ══════════════════════════════════════════════════════════════
class BypassJob:
    def __init__(self, job_id: str, url: str):
        self.id = job_id
        self.url = url
        self.url_key: str = _norm_url_identity(url)
        self.created_at: float = time.time()
        self.event = asyncio.Event()
        self.target_done_event = asyncio.Event()
        self.final_url: Optional[str] = None
        self.winner_label: str = "Direct Resolver"
        self.error: Optional[str] = None
        self.state: str = "PENDING"
        self.is_leader: bool = False
        self.sent_msg_ids: Dict[int, str] = {}
        self.target_chats: Dict[int, str] = {}   # chat_id -> target_key
        self.dispatched_targets: Set[str] = set()
        self.failed_targets: Set[str] = set()
        # Live progress stage telemetry for the animated status bar
        self.stage_idx: int = 0
        self.progress_pct: int = 12
        self.stage_detail: str = "validating link & checking cache..."
        self.attempt_num: int = 0
        self.total_attempts: int = 0

    def set_stage(self, stage_idx: int, pct: int, detail: str, attempt: Optional[int] = None, total: Optional[int] = None) -> None:
        self.stage_idx = max(0, stage_idx)
        self.progress_pct = max(self.progress_pct, min(98, int(pct)))
        self.stage_detail = detail
        if attempt is not None:
            self.attempt_num = attempt
        if total is not None:
            self.total_attempts = total


class MultiTargetEngine:
    def __init__(self) -> None:
        self.client: Optional[Any] = None
        self.connected: bool = False
        self.account_label: str = ""
        self.active_jobs: Dict[str, BypassJob] = {}
        self.jobs_lock = threading.Lock()
        self.bot_targets: List[Dict[str, Any]] = []
        self.group_targets: List[Dict[str, Any]] = []
        self.total_bypasses: int = 0
        self.successful_bypasses: int = 0
        self.failed_bypasses: int = 0
        self.cache_hits: int = 0
        self.start_time: float = time.time()

        # ── Telegram Account Safety Shield State ──
        self._rr_index: int = 0
        self._send_lock: Optional[asyncio.Lock] = None
        self._last_global_send: float = 0.0
        self._last_chat_send: Dict[str, float] = {}
        self._send_timestamps: Deque[float] = deque()
        self._target_cooldowns: Dict[str, float] = {}  # target_key -> unix expiry
        self.flood_until: float = 0.0
        self.flood_reason: str = ""
        self.result_cache: Dict[str, Tuple[str, str, float]] = {}  # url_key -> (final_url, source, expires_at)

    def _get_send_lock(self) -> asyncio.Lock:
        if self._send_lock is None:
            self._send_lock = asyncio.Lock()
        return self._send_lock

    def create_job(self, url: str) -> BypassJob:
        job = BypassJob(secrets.token_hex(6), url)
        with self.jobs_lock:
            self.active_jobs[job.id] = job
        return job

    def find_or_claim_leader(self, job: BypassJob) -> Optional[BypassJob]:
        """Atomically joins an existing leader job for the same URL or claims leadership."""
        with self.jobs_lock:
            for j in self.active_jobs.values():
                if j.id != job.id and j.state == "PENDING" and j.is_leader and j.url_key == job.url_key:
                    return j
            job.is_leader = True
            return None

    def cleanup_job(self, job_id: str) -> None:
        with self.jobs_lock:
            self.active_jobs.pop(job_id, None)

    def get_cached_result(self, url: str) -> Optional[Tuple[str, str]]:
        key = _norm_url_identity(url)
        entry = self.result_cache.get(key)
        if not entry:
            return None
        final_url, src, exp = entry
        if time.time() > exp:
            self.result_cache.pop(key, None)
            return None
        return final_url, src

    def set_cached_result(self, url: str, final_url: str, source: str) -> None:
        if len(self.result_cache) >= 500:
            now = time.time()
            expired = [k for k, (_, _, exp) in self.result_cache.items() if now > exp]
            for k in expired:
                self.result_cache.pop(k, None)
            if len(self.result_cache) >= 500:
                oldest_key = next(iter(self.result_cache))
                self.result_cache.pop(oldest_key, None)
        self.result_cache[_norm_url_identity(url)] = (final_url, source, time.time() + BYPASS_CACHE_TTL_SEC)

    def _prune_send_history(self, now: float) -> None:
        cutoff = now - 3600.0
        while self._send_timestamps and self._send_timestamps[0] < cutoff:
            self._send_timestamps.popleft()

    def send_counts(self) -> Tuple[int, int]:
        now = time.time()
        self._prune_send_history(now)
        per_min = sum(1 for ts in self._send_timestamps if now - ts <= 60.0)
        return per_min, len(self._send_timestamps)

    def check_safety_gate(self) -> Tuple[bool, str]:
        """Checks global FloodWait/PeerFlood cooldown and minute/hour anti-spam caps."""
        now = time.time()
        if now < self.flood_until:
            rem = max(1, int(self.flood_until - now))
            return False, f"Engine cooling down ({rem}s) for account safety. Please try again shortly."
        per_min, per_hour = self.send_counts()
        if per_min >= USERBOT_MAX_PER_MIN:
            return False, "High traffic — cooling down for a few seconds to keep service safe. Please retry shortly."
        if per_hour >= USERBOT_MAX_PER_HOUR:
            return False, "Hourly safety limit reached to protect the engine account. Please try again later."
        return True, ""

    def trigger_global_cooldown(self, seconds: int, reason: str) -> None:
        until = time.time() + max(5, int(seconds))
        if until > self.flood_until:
            self.flood_until = until
            self.flood_reason = reason

    def set_target_cooldown(self, target_key: str, seconds: int = 60) -> None:
        self._target_cooldowns[target_key] = time.time() + max(5, seconds)

    def pick_rotated_targets(self) -> List[Dict[str, Any]]:
        """Returns active targets rotated via round-robin, placing non-cooldown targets first."""
        targets = self.all_targets()
        if not targets:
            return []
        now = time.time()
        start = self._rr_index % len(targets)
        self._rr_index = (self._rr_index + 1) % len(targets)
        rotated = targets[start:] + targets[:start]
        healthy = [t for t in rotated if now >= self._target_cooldowns.get(t["key"], 0.0)]
        cooling = [t for t in rotated if now < self._target_cooldowns.get(t["key"], 0.0)]
        return healthy + cooling

    async def safe_send_message(self, target: Dict[str, Any], text: str) -> Any:
        """
        Serialized, humanized userbot message sender:
        - Enforces global cooldown, minute/hour hard caps, global minimum spacing + jitter,
          and per-chat spacing so Telegram never flags bursty/bot-like account behavior.
        """
        async with self._get_send_lock():
            ok, err = self.check_safety_gate()
            if not ok:
                raise RuntimeError(err)

            now = time.time()
            key = target["key"]
            wait_global = (self._last_global_send + USERBOT_MIN_DELAY_SEC) - now
            wait_chat = (self._last_chat_send.get(key, 0.0) + USERBOT_CHAT_COOLDOWN_SEC) - now
            needed_wait = max(0.0, wait_global, wait_chat)
            jitter = random.uniform(0.35, 1.05)
            total_sleep = needed_wait + jitter if self._last_global_send > 0 else random.uniform(0.2, 0.55)
            if total_sleep > 0:
                await asyncio.sleep(total_sleep)

            # Re-check safety gate after sleeping
            ok, err = self.check_safety_gate()
            if not ok:
                raise RuntimeError(err)
            if not self.client or not self.connected:
                raise RuntimeError("Bypass Engine is offline.")

            sent = await self.client.send_message(target["entity"], text)
            sent_ts = time.time()
            self._last_global_send = sent_ts
            self._last_chat_send[key] = sent_ts
            self._send_timestamps.append(sent_ts)
            self._prune_send_history(sent_ts)
            return sent

    def all_targets(self) -> List[Dict[str, Any]]:
        return self.bot_targets + self.group_targets

    def target_chat_ids(self) -> Set[int]:
        ids: Set[int] = set()
        for t in self.all_targets():
            for cid in t.get("chat_ids", ()):
                if cid is not None:
                    ids.add(cid)
            if t.get("chat_id") is not None:
                ids.add(t["chat_id"])
        return ids


engine = MultiTargetEngine()
GLOBAL_ASYNC_LOOP: Optional[asyncio.AbstractEventLoop] = None

_RX_RESULT = re.compile(
    r"(?:Got\s*Result|Bypassed\s*(?:Link|Url)?|Direct\s*Link|Final\s*Link|Destination|Result)[^:\n]*:?-?\s*[`*]*\s*(https?://[^\s*`\n]+)",
    re.I,
)
_RX_PROGRESS = re.compile(r"\b(?:bypassing|processing|please\s*wait|loading|checking|fetching)\b", re.I)
_RX_FAIL = re.compile(r"\b(?:invalid|unsupported|not\s*found|error|failed|cannot|unable|expired|wrong|sorry)\b", re.I)
_RX_RATE = re.compile(r"\b(?:rate\s*limit|flood|try\s*again|limit\s*reached|slow\s*down)\b", re.I)


_PROMO_BTN_WORDS = ("join", "channel", "update", "support", "owner", "group", "share", "donate", "buy", "vip", "premium")


def _extract_button_urls(msg: Any) -> List[str]:
    """Extracts destination URLs from inline keyboard buttons, skipping promo/channel buttons."""
    urls: List[str] = []
    buttons = getattr(msg, "buttons", None)
    if buttons:
        for row in buttons:
            for btn in row:
                b_text = (getattr(btn, "text", "") or "").lower()
                if any(w in b_text for w in _PROMO_BTN_WORDS):
                    continue
                u = getattr(btn, "url", None)
                if not u and getattr(btn, "button", None) is not None:
                    u = getattr(btn.button, "url", None)
                if u and isinstance(u, str):
                    urls.append(u)
    markup = getattr(msg, "reply_markup", None)
    rows = getattr(markup, "rows", None) if markup else None
    if rows:
        for row in rows:
            for btn in getattr(row, "buttons", None) or []:
                b_text = (getattr(btn, "text", "") or "").lower()
                if any(w in b_text for w in _PROMO_BTN_WORDS):
                    continue
                u = getattr(btn, "url", None)
                if u and isinstance(u, str):
                    urls.append(u)
    return urls


def _extract_utf16_slice(text: str, offset: int, length: int) -> str:
    """Extracts a Telegram entity substring using UTF-16 code units (handles emojis accurately)."""
    try:
        raw = text.encode("utf-16-le")
        start = max(0, int(offset) * 2)
        end = max(start, (int(offset) + int(length)) * 2)
        return raw[start:end].decode("utf-16-le", errors="ignore")
    except Exception:
        return text[offset : offset + length]


def parse_engine_reply(
    text: str,
    entities: list,
    original_url: str,
    button_urls: Optional[List[str]] = None,
) -> Optional[Dict[str, Any]]:
    """
    ALWAYS extracts valid destination URLs BEFORE checking failure keywords,
    so replies containing words like 'error/invalid' in disclaimers never trigger false failures.
    """
    clean_text = text or ""

    # 1. Explicit labeled result URL in text
    m = _RX_RESULT.search(clean_text)
    if m:
        dest = clean_url(m.group(1))
        if is_valid_destination(dest, original_url):
            return {"status": "ok", "url": dest}

    # 2. Hyperlink entities (MessageEntityTextUrl / MessageEntityUrl with exact UTF-16 offsets)
    for ent in entities or []:
        url_val = getattr(ent, "url", None)
        if not url_val and MessageEntityUrl and isinstance(ent, MessageEntityUrl):
            off = getattr(ent, "offset", 0)
            lng = getattr(ent, "length", 0)
            url_val = _extract_utf16_slice(clean_text, off, lng)
        if url_val:
            if not url_val.startswith(("http://", "https://")) and "://" not in url_val and "." in url_val:
                url_val = "https://" + url_val.lstrip("/")
            dest = clean_url(url_val)
            if is_valid_destination(dest, original_url):
                return {"status": "ok", "url": dest}

    # 3. Plain URLs anywhere in text (checked before buttons to avoid promo buttons)
    for u in re.findall(r'https?://[^\s\n\)\]>"\']+', clean_text):
        dest = clean_url(u)
        if is_valid_destination(dest, original_url):
            return {"status": "ok", "url": dest}

    # 4. Inline keyboard button URLs (when bypass bot returns link only inside a button)
    for b_url in button_urls or []:
        dest = clean_url(b_url)
        if is_valid_destination(dest, original_url):
            return {"status": "ok", "url": dest}

    # 5. Ignore intermediate progress messages ("Bypassing...", "Please wait...")
    if _RX_PROGRESS.search(clean_text) and not _RX_FAIL.search(clean_text):
        return None

    # 6. Only treat as failure/rate-limit if NO valid destination URL was found
    if _RX_RATE.search(clean_text):
        return {"status": "rate_limit", "error": "Bypass engine is busy. Please try again shortly."}
    if _RX_FAIL.search(clean_text):
        return {"status": "failed", "error": "Link is unsupported or expired."}
    return None


def setup_userbot_handlers(client: Any) -> None:
    @client.on(events.NewMessage())
    @client.on(events.MessageEdited())
    async def on_target_reply(event):
        msg = event.message
        # Ignore our own outgoing messages to bypass bots/groups
        if getattr(msg, "out", False):
            return

        text = event.raw_text or ""
        reply_to_id = getattr(msg, "reply_to_msg_id", None)
        chat_id = event.chat_id

        allowed_chats = engine.target_chat_ids()
        if allowed_chats and chat_id not in allowed_chats:
            return

        matched_job: Optional[BypassJob] = None
        matched_target_key: Optional[str] = None
        with engine.jobs_lock:
            pending = [j for j in engine.active_jobs.values() if j.state == "PENDING"]
            # Priority 1: Exact reply_to_msg_id match
            for job in pending:
                if reply_to_id and reply_to_id in job.sent_msg_ids:
                    matched_job = job
                    matched_target_key = job.sent_msg_ids[reply_to_id]
                    break
            # Priority 2: Original URL appears inside reply text
            if not matched_job and text:
                low_text = text.lower()
                for job in pending:
                    if clean_url(job.url).lower() in low_text:
                        matched_job = job
                        matched_target_key = job.target_chats.get(chat_id, f"chat:{chat_id}")
                        break
            # Priority 3: Standalone reply (no quote, no original URL) from a target chat with an active job
            if not matched_job:
                chat_jobs = [j for j in pending if chat_id in j.target_chats]
                if chat_jobs:
                    # Pick most recently created pending job dispatched to this bot/group
                    chat_jobs.sort(key=lambda j: j.created_at, reverse=True)
                    matched_job = chat_jobs[0]
                    matched_target_key = matched_job.target_chats.get(chat_id, f"chat:{chat_id}")

        if not matched_job:
            return

        btn_urls = _extract_button_urls(msg)
        parsed = parse_engine_reply(text, msg.entities or [], matched_job.url, button_urls=btn_urls)
        if not parsed:
            return

        if parsed["status"] == "ok" and parsed.get("url"):
            matched_job.final_url = parsed["url"]
            matched_job.winner_label = matched_target_key or "Bypass Engine"
            matched_job.state = "SUCCESS"
            matched_job.target_done_event.set()
            matched_job.event.set()
        elif parsed["status"] in ("failed", "rate_limit"):
            if matched_target_key:
                matched_job.failed_targets.add(matched_target_key)
                if parsed["status"] == "rate_limit":
                    engine.set_target_cooldown(matched_target_key, seconds=60)
            matched_job.error = sanitize_engine_names(parsed.get("error"))
            matched_job.target_done_event.set()
            if matched_job.dispatched_targets and matched_job.dispatched_targets.issubset(matched_job.failed_targets):
                matched_job.event.set()


async def execute_bypass_job(job_id: str) -> Dict[str, Any]:
    with engine.jobs_lock:
        job = engine.active_jobs.get(job_id)
    if not job:
        return {"status": False, "message": "Job not found."}

    t0 = time.time()
    target_url = job.url

    job.set_stage(0, 14, "validating url & checking instant cache...")
    ok_url, url_err = is_safe_external_url(target_url)
    if not ok_url:
        return {"status": False, "message": url_err, "response_ms": "0ms"}

    # Step 0a: Instant result cache (0 Telegram userbot messages sent)
    cached = engine.get_cached_result(target_url)
    if cached:
        final_url, src = cached
        engine.total_bypasses += 1
        engine.successful_bypasses += 1
        engine.cache_hits += 1
        job.set_stage(4, 100, "instant cache hit!")
        job.state = "SUCCESS"
        job.final_url = final_url
        return {
            "status": True,
            "url": final_url,
            "response_ms": f"{int((time.time() - t0) * 1000)}ms",
            "source": f"{src} (Cached)",
        }

    # Step 0b: Coalesce duplicate in-flight requests atomically (prevents double-sending & deadlocks)
    existing = engine.find_or_claim_leader(job)
    if existing:
        job.set_stage(2, 55, "joining active resolution stream...")
        try:
            await asyncio.wait_for(existing.event.wait(), timeout=MAX_BYPASS_TIMEOUT_SEC)
        except asyncio.TimeoutError:
            pass
        if existing.state == "SUCCESS" and existing.final_url:
            engine.total_bypasses += 1
            engine.successful_bypasses += 1
            engine.cache_hits += 1
            job.set_stage(4, 100, "resolved via shared stream!")
            job.state = "SUCCESS"
            job.final_url = existing.final_url
            return {
                "status": True,
                "url": existing.final_url,
                "response_ms": f"{int((time.time() - t0) * 1000)}ms",
                "source": f"{existing.winner_label} (Shared)",
            }

    # Step 1: Fast direct unshortener (capped at 4.5s; 0 Telegram userbot messages if resolved directly)
    job.set_stage(1, 30, "tracing direct redirects & headers...")
    try:
        direct_res = await asyncio.wait_for(fast_direct_bypass(target_url), timeout=4.5)
    except asyncio.TimeoutError:
        direct_res = None
    if direct_res and is_valid_destination(direct_res, target_url):
        engine.total_bypasses += 1
        engine.successful_bypasses += 1
        engine.set_cached_result(target_url, direct_res, "Direct Resolver")
        job.set_stage(4, 100, "direct destination extracted!")
        job.state = "SUCCESS"
        job.final_url = direct_res
        job.event.set()
        return {
            "status": True,
            "url": direct_res,
            "response_ms": f"{int((time.time() - t0) * 1000)}ms",
            "source": "Direct Resolver",
        }

    # Step 2: Account Safety Gate before touching Telethon userbot
    job.set_stage(2, 48, "clearing account safety shield & queue...")
    if not engine.client or not engine.connected:
        job.state = "FAILED"
        job.error = "Bypass Engine is offline. Admin must connect a StringSession via /start or /gensession."
        job.event.set()
        return {
            "status": False,
            "message": job.error,
            "response_ms": f"{int((time.time() - t0) * 1000)}ms",
        }

    safe_ok, safe_err = engine.check_safety_gate()
    if not safe_ok:
        job.state = "FAILED"
        job.error = safe_err
        job.event.set()
        return {
            "status": False,
            "message": safe_err,
            "response_ms": f"{int((time.time() - t0) * 1000)}ms",
        }

    targets = engine.pick_rotated_targets()
    if not targets:
        job.state = "FAILED"
        job.error = "No bypass bots or groups resolved. Check BYPASS_BOT_1..3 and BYPASS_GROUP_1..2."
        job.event.set()
        return {
            "status": False,
            "message": job.error,
            "response_ms": f"{int((time.time() - t0) * 1000)}ms",
        }

    # Step 3: Safe Round-Robin Single-Target Dispatch + Automatic Failover
    # Sends to ONE healthy target at a time (never blasts all chats simultaneously!)
    deadline = t0 + MAX_BYPASS_TIMEOUT_SEC
    total_targets = len(targets)
    for idx, t in enumerate(targets):
        if job.state == "SUCCESS" and job.final_url:
            break
        remaining = deadline - time.time()
        if remaining <= 2.0:
            break

        safe_ok, safe_err = engine.check_safety_gate()
        if not safe_ok:
            job.error = safe_err
            break

        key = t["key"]
        job.target_done_event.clear()
        job.dispatched_targets.add(key)
        for cid in t.get("chat_ids", ()):
            if cid is not None:
                job.target_chats[cid] = key
        if t.get("chat_id") is not None:
            job.target_chats[t["chat_id"]] = key

        if idx == 0:
            job.set_stage(2, 58, "dispatching to primary bypass node...", attempt=1, total=total_targets)
        else:
            job.set_stage(2, 64, f"switching to backup node ({idx + 1}/{total_targets})...", attempt=idx + 1, total=total_targets)

        try:
            msg_text = f"{GROUP_BYPASS_CMD} {target_url}" if t["kind"] == "group" else target_url
            sent = await engine.safe_send_message(t, msg_text)
            job.sent_msg_ids[sent.id] = key
            job.set_stage(3, 72, "decoding shortlink & awaiting engine reply...", attempt=idx + 1, total=total_targets)
        except FloodWaitError as fw:
            wait_sec = int(getattr(fw, "seconds", 60) or 60) + 5
            engine.trigger_global_cooldown(wait_sec, f"FloodWait ({wait_sec}s)")
            logger.warning(f"Account Safety Shield: FloodWaitError — pausing userbot sends for {wait_sec}s.")
            asyncio.create_task(
                send_log_channel(
                    f"🛡 <b>Account Safety Shield Triggered</b>\n\n"
                    f"• ⚠️ Telegram requested <code>FloodWait ({wait_sec}s)</code>.\n"
                    f"• ⏸ All userbot sends paused automatically for <b>{wait_sec}s</b> to protect your account."
                )
            )
            job.error = f"Engine cooling down ({wait_sec}s) for account safety. Please try again shortly."
            break
        except PeerFloodError:
            engine.trigger_global_cooldown(PEER_FLOOD_COOLDOWN_SEC, "PeerFlood")
            logger.error("Account Safety Shield: PeerFloodError — pausing userbot for 30 minutes to prevent ban!")
            asyncio.create_task(
                send_log_channel(
                    f"🚨 <b>Account Safety Shield: PeerFlood Detected</b>\n\n"
                    f"• ⏸ Userbot sends paused for <b>{PEER_FLOOD_COOLDOWN_SEC // 60} minutes</b> automatically.\n"
                    f"• 🛡 No messages will be sent during cooldown to keep your Telegram account safe."
                )
            )
            job.error = "Engine paused temporarily for account safety. Please try again later."
            break
        except (AuthKeyDuplicatedError, SessionRevokedError, AuthKeyUnregisteredError, UserDeactivatedBanError) as auth_err:
            err_name = type(auth_err).__name__
            logger.error(f"Account Safety Shield: {err_name} — disconnecting cleanly without reconnect.")
            engine.connected = False
            try:
                if engine.client:
                    await engine.client.disconnect()
            except Exception:
                pass
            asyncio.create_task(
                send_log_channel(
                    f"⚠️ <b>Userbot Session Disconnected ({err_name})</b>\n\n"
                    f"Halted cleanly with zero reconnect spam.\n"
                    f"Admin: check your Telegram account and use <code>/gensession</code> if needed."
                )
            )
            job.error = "Bypass Engine is offline. Please try again later."
            break
        except RuntimeError as gate_err:
            job.error = str(gate_err)
            break
        except Exception as exc:
            logger.warning(f"Dispatch error for {t['label']}: {exc}")
            job.failed_targets.add(key)
            engine.set_target_cooldown(key, seconds=45)
            continue

        has_more = idx < len(targets) - 1
        wait_budget = min(float(PER_TARGET_WAIT_SEC), remaining) if has_more else remaining
        try:
            await asyncio.wait_for(job.target_done_event.wait(), timeout=max(1.0, wait_budget))
        except asyncio.TimeoutError:
            # Target didn't reply in time; rotate cleanly to next fallback target
            job.failed_targets.add(key)
            continue

        if job.state == "SUCCESS" and job.final_url:
            job.set_stage(4, 100, "clean destination verified!")
            break

    dur = f"{int((time.time() - t0) * 1000)}ms"
    if job.state == "SUCCESS" and job.final_url:
        engine.total_bypasses += 1
        engine.successful_bypasses += 1
        engine.set_cached_result(target_url, job.final_url, job.winner_label)
        return {
            "status": True,
            "url": job.final_url,
            "response_ms": dur,
            "source": job.winner_label,
        }

    job.state = "FAILED"
    job.event.set()
    engine.total_bypasses += 1
    engine.failed_bypasses += 1
    return {
        "status": False,
        "message": sanitize_engine_names(job.error or "Link timed out or is not supported."),
        "response_ms": dur,
    }


async def watch_userbot_disconnect(client: Any) -> None:
    try:
        await client.disconnected
    except (AuthKeyDuplicatedError, SessionRevokedError, AuthKeyUnregisteredError, UserDeactivatedBanError) as exc:
        err_name = type(exc).__name__
        logger.error(f"Telethon {err_name}: session terminated by Telegram. Halting reconnect cleanly.")
        engine.connected = False
        try:
            await client.disconnect()
        except Exception:
            pass
        asyncio.create_task(
            send_log_channel(
                f"⚠️ <b>Userbot Session Disconnected (v{VERSION})</b>\n\n"
                f"Reason: <code>{err_name}</code> (auto-reconnect disabled to protect account).\n"
                f"Admin: use <code>/gensession</code> when ready to connect a fresh session."
            )
        )
    except Exception as exc:
        logger.warning(f"Userbot disconnected: {exc}")
        engine.connected = False


async def restart_userbot(new_session: str) -> Tuple[bool, str]:
    global TELEGRAM_SESSION
    if not HAS_TELETHON or not TelegramClient or not StringSession:
        return False, "Telethon is not installed (run pip install -r requirements.txt)."
    if not TELEGRAM_API_ID or not TELEGRAM_API_HASH:
        return False, "TELEGRAM_API_ID and TELEGRAM_API_HASH must be set in .env."
    clean_session = new_session.strip()
    if not clean_session:
        return False, "Session string is empty."

    if engine.client:
        try:
            await engine.client.disconnect()
        except Exception:
            pass
        engine.client = None
        engine.connected = False

    try:
        client = TelegramClient(
            StringSession(clean_session),
            TELEGRAM_API_ID,
            TELEGRAM_API_HASH,
            auto_reconnect=False,
            connection_retries=2,
            retry_delay=3,
            flood_sleep_threshold=0,
            device_model=DEVICE_MODEL,
            system_version=SYSTEM_VERSION,
            app_version=APP_VERSION,
            lang_code=LANG_CODE,
            system_lang_code=SYSTEM_LANG_CODE,
        )
        await client.connect()
        if not await client.is_user_authorized():
            await client.disconnect()
            return False, "Session string is invalid or unauthorized."

        me = await client.get_me()
        engine.client = client
        engine.connected = True
        engine.flood_until = 0.0
        engine.flood_reason = ""
        TELEGRAM_SESSION = clean_session
        write_file_safe("session.txt", clean_session)

        # Resolve up to 3 Bots and 2 Groups calmly (paced to avoid ResolveUsernameRequest bursts)
        engine.bot_targets = []
        for idx, bot_ref in enumerate(get_configured_bots(), start=1):
            if idx > 1:
                await asyncio.sleep(0.9)
            try:
                ent = await client.get_entity(bot_ref)
                peer_id = tl_utils.get_peer_id(ent) if tl_utils else getattr(ent, "id", None)
                cid_set = {c for c in (peer_id, getattr(ent, "id", None)) if c is not None}
                engine.bot_targets.append({
                    "key": f"bot:{idx}:{peer_id}",
                    "kind": "bot",
                    "entity": ent,
                    "chat_id": peer_id,
                    "chat_ids": cid_set,
                    "label": f"Bot {idx} ({bot_ref})",
                })
                logger.info(f"Resolved bypass Bot {idx}: {bot_ref} (peer_id={peer_id})")
            except FloodWaitError as fw:
                wait_sec = int(getattr(fw, "seconds", 60) or 60) + 5
                engine.trigger_global_cooldown(wait_sec, f"Startup FloodWait ({wait_sec}s)")
                logger.warning(f"Startup FloodWait while resolving {bot_ref}: cooling down {wait_sec}s")
                break
            except Exception as exc:
                logger.warning(f"Could not resolve bypass Bot {idx} ({bot_ref}): {exc}")

        engine.group_targets = []
        for idx, grp_ref in enumerate(get_configured_groups(), start=1):
            await asyncio.sleep(0.9)
            try:
                ent = await client.get_entity(grp_ref)
                peer_id = tl_utils.get_peer_id(ent) if tl_utils else (grp_ref if isinstance(grp_ref, int) else getattr(ent, "id", None))
                cid_set = {c for c in (peer_id, getattr(ent, "id", None), grp_ref if isinstance(grp_ref, int) else None) if c is not None}
                engine.group_targets.append({
                    "key": f"group:{idx}:{peer_id}",
                    "kind": "group",
                    "entity": ent,
                    "chat_id": peer_id,
                    "chat_ids": cid_set,
                    "label": f"Group {idx} ({grp_ref})",
                })
                logger.info(f"Resolved bypass Group {idx}: {grp_ref} (peer_id={peer_id})")
            except Exception as exc:
                logger.warning(f"Could not resolve bypass Group {idx} ({grp_ref}): {exc}")

        setup_userbot_handlers(client)
        asyncio.create_task(watch_userbot_disconnect(client))

        account = f"{me.first_name} (@{me.username or me.id})"
        engine.account_label = account
        summary = f"{account} ({len(engine.bot_targets)} bots, {len(engine.group_targets)} groups)"
        logger.info(f"Userbot connected: {summary}")
        return True, summary
    except AuthKeyDuplicatedError:
        engine.connected = False
        engine.client = None
        return False, "AuthKeyDuplicatedError: Session used on two IPs. Generate a fresh StringSession via /gensession."
    except (SessionRevokedError, SecurityError) as exc:
        engine.connected = False
        engine.client = None
        return False, f"Session revoked ({type(exc).__name__}). Generate a fresh StringSession via /gensession."
    except SessionPasswordNeededError:
        engine.connected = False
        engine.client = None
        return False, "Two-step verification password required."
    except Exception as exc:
        engine.connected = False
        engine.client = None
        return False, f"Userbot connection error: {exc}"


# ══════════════════════════════════════════════════════════════
#  ADMIN-ONLY PHONE NUMBER STRINGSESSION GENERATOR (OTP + 2FA)
# ══════════════════════════════════════════════════════════════
# Per-admin interactive state:
#   { "step": "PHONE" | "OTP" | "2FA" | "PASTE", "client": TelegramClient|None, "phone": str, "phone_code_hash": str }
ADMIN_SESSION_FLOW: Dict[int, Dict[str, Any]] = {}


async def cleanup_admin_flow(user_id: int) -> None:
    state = ADMIN_SESSION_FLOW.pop(user_id, None)
    if state and state.get("client"):
        try:
            await state["client"].disconnect()
        except Exception:
            pass


async def handle_admin_session_step(chat_id: int, user_id: int, text: str, msg_id: Optional[int]) -> bool:
    """Handles Admin-only interactive Phone -> OTP -> 2FA or Paste StringSession steps."""
    state = ADMIN_SESSION_FLOW.get(user_id)
    if not state:
        return False

    if text.lower().startswith("/cancel"):
        await cleanup_admin_flow(user_id)
        await bot_api.send_message(chat_id, "❌ <b>Session setup cancelled.</b>")
        return True

    step = state.get("step")

    # ── Direct Paste Mode ──
    if step == "PASTE":
        await cleanup_admin_flow(user_id)
        if msg_id:
            await bot_api.delete_message(chat_id, msg_id)  # delete sensitive session message immediately
        wait_m = await bot_api.send_message(chat_id, "🔄 <b>Connecting Userbot with pasted StringSession...</b>")
        w_mid = wait_m.get("result", {}).get("message_id")
        ok, info = await restart_userbot(text)
        reply = f"✅ <b>Userbot Connected!</b>\n<code>{html.escape(info)}</code>" if ok else f"❌ <b>Connection Failed:</b>\n{html.escape(info)}"
        if w_mid:
            await bot_api.edit_message_text(chat_id, w_mid, reply)
        if ok:
            asyncio.create_task(send_log_channel(f"🔑 <b>StringSession Updated by Admin</b> [<code>{user_id}</code>]\n• Account: <code>{html.escape(info)}</code>"))
        return True

    # ── Phone Number Generator: Step 1 (Receive Mobile Number) ──
    if step == "PHONE":
        if not HAS_TELETHON or not TelegramClient or not StringSession:
            await cleanup_admin_flow(user_id)
            await bot_api.send_message(chat_id, "❌ Telethon is not installed on this server.")
            return True
        if not TELEGRAM_API_ID or not TELEGRAM_API_HASH:
            await cleanup_admin_flow(user_id)
            await bot_api.send_message(chat_id, "❌ Set <code>TELEGRAM_API_ID</code> and <code>TELEGRAM_API_HASH</code> in .env first.")
            return True

        phone = re.sub(r"[\s\-()]", "", text)
        if not re.match(r"^\+?\d{7,16}$", phone):
            await bot_api.send_message(
                chat_id,
                "⚠️ Invalid phone format. Send your mobile number with country code (e.g. <code>+919876543210</code>) or /cancel.",
            )
            return True
        if not phone.startswith("+"):
            phone = "+" + phone

        if msg_id:
            await bot_api.delete_message(chat_id, msg_id)  # protect phone number in chat

        wait_m = await bot_api.send_message(chat_id, f"📱 <b>Sending Telegram OTP to</b> <code>{html.escape(phone)}</code>...")
        w_mid = wait_m.get("result", {}).get("message_id")
        temp_client = TelegramClient(
            StringSession(),
            TELEGRAM_API_ID,
            TELEGRAM_API_HASH,
            device_model=DEVICE_MODEL,
            system_version=SYSTEM_VERSION,
            app_version=APP_VERSION,
            lang_code=LANG_CODE,
            system_lang_code=SYSTEM_LANG_CODE,
        )
        try:
            await temp_client.connect()
            sent_code = await temp_client.send_code_request(phone)
            state["client"] = temp_client
            state["phone"] = phone
            state["phone_code_hash"] = sent_code.phone_code_hash
            state["step"] = "OTP"
            otp_prompt = (
                f"📩 <b>OTP Sent to</b> <code>{html.escape(phone)}</code>\n"
                f"📱 <b>Device:</b> <code>{html.escape(DEVICE_MODEL)} ({html.escape(SYSTEM_VERSION)})</code>\n\n"
                f"Enter the 5-digit code from Telegram <b>with spaces</b> (example: <code>1 2 3 4 5</code>) so Telegram does not expire it.\n\n"
                f"<i>Send /cancel anytime to abort.</i>"
            )
            if w_mid:
                await bot_api.edit_message_text(chat_id, w_mid, otp_prompt)
            else:
                await bot_api.send_message(chat_id, otp_prompt)
        except PhoneNumberInvalidError:
            await temp_client.disconnect()
            await cleanup_admin_flow(user_id)
            await bot_api.send_message(chat_id, "❌ Invalid Telegram phone number. Start again with /gensession.")
        except FloodWaitError as fw:
            await temp_client.disconnect()
            await cleanup_admin_flow(user_id)
            await bot_api.send_message(chat_id, f"⏳ Telegram FloodWait: please retry after {getattr(fw, 'seconds', 60)}s.")
        except Exception as exc:
            await temp_client.disconnect()
            await cleanup_admin_flow(user_id)
            await bot_api.send_message(chat_id, f"❌ Could not send OTP: <code>{html.escape(str(exc))}</code>")
        return True

    # ── Phone Number Generator: Step 2 (Receive OTP Code) ──
    if step == "OTP":
        code = re.sub(r"\D", "", text)
        if msg_id:
            await bot_api.delete_message(chat_id, msg_id)
        if len(code) < 4 or len(code) > 8:
            await bot_api.send_message(chat_id, "⚠️ Please send the numeric OTP code (e.g. <code>1 2 3 4 5</code>) or /cancel.")
            return True

        temp_client = state.get("client")
        phone = state.get("phone", "")
        code_hash = state.get("phone_code_hash", "")
        if not temp_client:
            await cleanup_admin_flow(user_id)
            await bot_api.send_message(chat_id, "❌ Session expired. Run /gensession again.")
            return True

        try:
            await temp_client.sign_in(phone=phone, code=code, phone_code_hash=code_hash)
            session_str = temp_client.session.save()
            await cleanup_admin_flow(user_id)
            ok, info = await restart_userbot(session_str)
            # Always deliver the generated StringSession to the Admin so they can back it up
            await bot_api.send_message(
                chat_id,
                f"🔑 <b>Your Generated Telethon StringSession</b>\n\n"
                f"<code>{html.escape(session_str)}</code>\n\n"
                f"📱 <b>Device:</b> <code>{html.escape(DEVICE_MODEL)}</code>\n"
                f"👆 <i>Tap the code above to copy &amp; save safely. Keep it private!</i>",
                reply_markup={"inline_keyboard": [[{"text": "❌ Delete Session", "callback_data": "cmd_close", "style": "danger"}]]},
                auto_delete=False,
            )
            if ok:
                await bot_api.send_message(
                    chat_id,
                    f"✅ <b>StringSession Connected!</b>\n\n"
                    f"• 👤 <b>Account:</b> <code>{html.escape(info)}</code>\n"
                    f"• 💾 Saved automatically to <code>session.txt</code>.",
                )
                asyncio.create_task(send_log_channel(f"📱 <b>New StringSession Generated (Phone)</b>\n• Admin: <code>{user_id}</code>\n• Device: <code>{html.escape(DEVICE_MODEL)}</code>\n• Connected: <code>{html.escape(info)}</code>"))
            else:
                await bot_api.send_message(chat_id, f"❌ Generated session above, but userbot connect failed: {html.escape(info)}")
        except SessionPasswordNeededError:
            state["step"] = "2FA"
            await bot_api.send_message(
                chat_id,
                "🔐 <b>Two-Step Verification (2FA) Enabled</b>\n\nPlease send your Telegram 2FA cloud password (it will be deleted immediately after reading), or /cancel.",
            )
        except PhoneCodeInvalidError:
            await bot_api.send_message(chat_id, "❌ Wrong OTP code. Try entering the code again (with spaces) or /cancel.")
        except PhoneCodeExpiredError:
            await cleanup_admin_flow(user_id)
            await bot_api.send_message(chat_id, "❌ OTP code expired. Run /gensession to request a new code.")
        except Exception as exc:
            await cleanup_admin_flow(user_id)
            await bot_api.send_message(chat_id, f"❌ Sign-in failed: <code>{html.escape(str(exc))}</code>")
        return True

    # ── Phone Number Generator: Step 3 (Receive 2FA Password) ──
    if step == "2FA":
        if msg_id:
            await bot_api.delete_message(chat_id, msg_id)
        temp_client = state.get("client")
        if not temp_client:
            await cleanup_admin_flow(user_id)
            await bot_api.send_message(chat_id, "❌ Session expired. Run /gensession again.")
            return True
        try:
            await temp_client.sign_in(password=text)
            session_str = temp_client.session.save()
            await cleanup_admin_flow(user_id)
            ok, info = await restart_userbot(session_str)
            # Always deliver the generated StringSession to the Admin so they can back it up
            await bot_api.send_message(
                chat_id,
                f"🔑 <b>Your Generated Telethon StringSession</b>\n\n"
                f"<code>{html.escape(session_str)}</code>\n\n"
                f"📱 <b>Device:</b> <code>{html.escape(DEVICE_MODEL)}</code>\n"
                f"👆 <i>Tap the code above to copy &amp; save safely. Keep it private!</i>",
                reply_markup={"inline_keyboard": [[{"text": "❌ Delete Session", "callback_data": "cmd_close", "style": "danger"}]]},
                auto_delete=False,
            )
            if ok:
                await bot_api.send_message(
                    chat_id,
                    f"✅ <b>2FA Verified — StringSession Connected!</b>\n\n"
                    f"• 👤 <b>Account:</b> <code>{html.escape(info)}</code>\n"
                    f"• 💾 Saved automatically to <code>session.txt</code>.",
                )
                asyncio.create_task(send_log_channel(f"📱 <b>New StringSession Generated (Phone + 2FA)</b>\n• Admin: <code>{user_id}</code>\n• Device: <code>{html.escape(DEVICE_MODEL)}</code>\n• Connected: <code>{html.escape(info)}</code>"))
            else:
                await bot_api.send_message(chat_id, f"❌ Generated session above, but userbot connect failed: {html.escape(info)}")
        except Exception as exc:
            await cleanup_admin_flow(user_id)
            await bot_api.send_message(chat_id, f"❌ 2FA login failed: <code>{html.escape(str(exc))}</code>")
        return True

    return False


# ══════════════════════════════════════════════════════════════
#  TELEGRAM BOT API (STYLED BUTTONS + FALLBACK + 5-MIN AUTO-DELETE)
# ══════════════════════════════════════════════════════════════
def schedule_auto_delete(chat_id: Union[int, str], message_id: Optional[int], delay_sec: int = AUTO_DELETE_SECONDS) -> None:
    """Deletes a Telegram message after AUTO_DELETE_SECONDS (default: 5 min = 300s)."""
    if not chat_id or not message_id or delay_sec <= 0:
        return

    async def _delete_later() -> None:
        await asyncio.sleep(delay_sec)
        try:
            await bot_api.delete_message(chat_id, message_id)
        except Exception:
            pass

    if GLOBAL_ASYNC_LOOP and GLOBAL_ASYNC_LOOP.is_running():
        GLOBAL_ASYNC_LOOP.create_task(_delete_later())


def _strip_button_styles(markup: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Fallback helper removing 'style' key if a Telegram client/API rejects colored button styles."""
    if not markup or not isinstance(markup, dict):
        return markup
    clean = dict(markup)
    if "inline_keyboard" in clean and isinstance(clean["inline_keyboard"], list):
        clean["inline_keyboard"] = [
            [{k: v for k, v in btn.items() if k != "style"} if isinstance(btn, dict) else btn for btn in row]
            for row in clean["inline_keyboard"]
        ]
    return clean


class TelegramBotAPI:
    def __init__(self, token: str) -> None:
        self.token = token.strip()
        self.base_url = f"https://api.telegram.org/bot{self.token}"
        self.session: Any = None
        self.online: bool = False
        self.verified_username: str = ""

    async def get_session(self) -> Any:
        if aiohttp and (not self.session or self.session.closed):
            self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=45))
        return self.session

    async def _raw_post(self, method: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        url = f"{self.base_url}/{method}"
        if aiohttp:
            s = await self.get_session()
            if s:
                try:
                    async with s.post(url, json=payload) as resp:
                        return await resp.json()
                except Exception as exc:
                    return {"ok": False, "description": str(exc)}

        def _sync_post() -> Dict[str, Any]:
            body = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=35) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                try:
                    return json.loads(e.read().decode("utf-8"))
                except Exception:
                    return {"ok": False, "description": str(e)}
            except Exception as e:
                return {"ok": False, "description": str(e)}

        return await asyncio.to_thread(_sync_post)

    async def request(self, method: str, data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if not self.token:
            return {"ok": False, "description": "BOT_TOKEN not configured"}
        payload = dict(data or {})
        res = await self._raw_post(method, payload)
        # Keep Bot API 9.4 primary/success/danger styles; auto-fallback cleanly only if Telegram rejects style with 400
        if not res.get("ok") and res.get("error_code") == 400 and "reply_markup" in payload:
            fallback_payload = dict(payload)
            fallback_payload["reply_markup"] = _strip_button_styles(payload["reply_markup"])
            return await self._raw_post(method, fallback_payload)
        return res

    async def verify(self) -> Tuple[bool, str]:
        if not self.token:
            self.online = False
            return False, "Token not configured"
        res = await self.request("getMe")
        if res.get("ok"):
            self.online = True
            self.verified_username = res.get("result", {}).get("username", BOT_USERNAME)
            return True, self.verified_username
        self.online = False
        return False, res.get("description", "Invalid token")

    @staticmethod
    def wrap_blockquote(text: Optional[str]) -> str:
        """Wraps the entire HTML text in a Telegram <blockquote>...</blockquote> block."""
        if not text:
            return ""
        stripped = text.strip()
        if stripped.startswith("<blockquote") and stripped.endswith("</blockquote>"):
            return stripped
        return f"<blockquote>{stripped}</blockquote>"

    async def send_message(
        self,
        chat_id: Union[int, str],
        text: str,
        reply_markup: Optional[Dict[str, Any]] = None,
        reply_to_message_id: Optional[int] = None,
        auto_delete: bool = False,
        blockquote: bool = True,
    ) -> Dict[str, Any]:
        formatted_text = self.wrap_blockquote(text) if blockquote else text
        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "text": formatted_text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        if reply_to_message_id:
            payload["reply_to_message_id"] = reply_to_message_id
        res = await self.request("sendMessage", payload)
        if auto_delete and res.get("ok"):
            msg_id = res.get("result", {}).get("message_id")
            schedule_auto_delete(chat_id, msg_id, AUTO_DELETE_SECONDS)
        return res

    async def send_photo(
        self,
        chat_id: Union[int, str],
        photo: str,
        caption: Optional[str] = None,
        reply_markup: Optional[Dict[str, Any]] = None,
        auto_delete: bool = False,
        blockquote: bool = True,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"chat_id": chat_id, "photo": photo, "parse_mode": "HTML"}
        if caption:
            payload["caption"] = self.wrap_blockquote(caption) if blockquote else caption
        if reply_markup:
            payload["reply_markup"] = reply_markup
        res = await self.request("sendPhoto", payload)
        if auto_delete and res.get("ok"):
            msg_id = res.get("result", {}).get("message_id")
            schedule_auto_delete(chat_id, msg_id, AUTO_DELETE_SECONDS)
        return res

    async def edit_message_text(
        self,
        chat_id: Union[int, str],
        message_id: int,
        text: str,
        reply_markup: Optional[Dict[str, Any]] = None,
        blockquote: bool = True,
    ) -> Dict[str, Any]:
        formatted_text = self.wrap_blockquote(text) if blockquote else text
        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": formatted_text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        return await self.request("editMessageText", payload)

    async def edit_message_caption(
        self,
        chat_id: Union[int, str],
        message_id: int,
        caption: str,
        reply_markup: Optional[Dict[str, Any]] = None,
        blockquote: bool = True,
    ) -> Dict[str, Any]:
        formatted_caption = self.wrap_blockquote(caption) if blockquote else caption
        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "caption": formatted_caption,
            "parse_mode": "HTML",
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        return await self.request("editMessageCaption", payload)

    async def copy_message(
        self,
        chat_id: Union[int, str],
        from_chat_id: Union[int, str],
        message_id: int,
    ) -> Dict[str, Any]:
        return await self.request(
            "copyMessage",
            {
                "chat_id": chat_id,
                "from_chat_id": from_chat_id,
                "message_id": message_id,
            },
        )

    async def delete_message(self, chat_id: Union[int, str], message_id: int) -> Dict[str, Any]:
        return await self.request("deleteMessage", {"chat_id": chat_id, "message_id": message_id})

    async def answer_callback_query(self, callback_query_id: str, text: Optional[str] = None, show_alert: bool = False) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"callback_query_id": callback_query_id, "show_alert": show_alert}
        if text:
            payload["text"] = text
        return await self.request("answerCallbackQuery", payload)


bot_api = TelegramBotAPI(BOT_TOKEN)


# ══════════════════════════════════════════════════════════════
#  LOGS CHANNEL HELPER (PERMANENT — NEVER AUTO-DELETED)
# ══════════════════════════════════════════════════════════════
async def send_log_channel(text: str, reply_markup: Optional[Dict[str, Any]] = None) -> None:
    """Sends a permanent log entry to LOGS_CHANNEL_ID (or OWNER_ID fallback)."""
    if not LOGS_CHANNEL_ID or not bot_api.token:
        return
    try:
        res = await bot_api.send_message(LOGS_CHANNEL_ID, text, reply_markup=reply_markup, auto_delete=False)
        if not res.get("ok") and reply_markup is not None:
            # Retry without inline buttons if Telegram rejects an unusual URL in reply_markup
            res = await bot_api.send_message(LOGS_CHANNEL_ID, text, reply_markup=None, auto_delete=False)
        if not res.get("ok"):
            logger.warning(f"Logs channel notice ({LOGS_CHANNEL_ID}): {res.get('description')}")
    except Exception as exc:
        logger.warning(f"Could not post to logs channel: {exc}")


async def log_bypass_event(
    user_id: int,
    first_name: str,
    username: Optional[str],
    orig_url: str,
    final_url: str,
    duration_str: str,
    source: str,
) -> None:
    user_mention = f'<a href="tg://user?id={user_id}">{html.escape(first_name or "User")}</a>'
    dm_url = f"https://t.me/{username}" if username else f"tg://user?id={user_id}"
    log_text = (
        f"⚡ <b>New Link Bypassed (v{VERSION})</b>\n\n"
        f"• 👤 <b>User:</b> {user_mention} [<code>{user_id}</code>]\n"
        f"• ⏱ <b>Time:</b> <code>{duration_str}</code>\n"
        f"• 🛡 <b>Engine:</b> <code>{html.escape(sanitize_engine_names(source))}</code>\n\n"
        f"🔗 <b>Original:</b>\n{html.escape(orig_url)}\n\n"
        f"🎯 <b>Bypassed:</b>\n{html.escape(final_url)}"
    )
    markup = {
        "inline_keyboard": [
            [
                {"text": "👤 User Profile", "url": dm_url, "style": "primary"},
                {"text": "🔗 Bypassed Link", "url": final_url, "style": "success"},
            ]
        ]
    }
    await send_log_channel(log_text, reply_markup=markup)


# ══════════════════════════════════════════════════════════════
#  ADMIN CHECK & STYLED INLINE KEYBOARDS (PRIMARY / SUCCESS / DANGER)
# ══════════════════════════════════════════════════════════════
def is_admin_user(user_id: Optional[int]) -> bool:
    """Strict fail-closed Admin check: ONLY configured OWNER_ID / ADMIN_IDS."""
    return bool(user_id is not None and ADMIN_IDS and user_id in ADMIN_IDS)


def build_start_markup(user_id: Optional[int]) -> Dict[str, Any]:
    rows: List[List[Dict[str, Any]]] = []
    # Strictly Admin-Only StringSession controls — hidden from regular users
    if is_admin_user(user_id):
        rows.append([{"text": "📱 Generate String (Mobile)", "callback_data": "cmd_gen_phone", "style": "primary"}])
        rows.append([{"text": "📋 Paste StringSession", "callback_data": "cmd_paste_session", "style": "success"}])
    rows.append([
        {"text": "ℹ️ Help", "callback_data": "cmd_help", "style": "primary"},
        {"text": "📖 About", "callback_data": "cmd_about", "style": "success"},
    ])
    return {"inline_keyboard": rows}


def build_start_text(first_name: str) -> str:
    mins = max(1, AUTO_DELETE_SECONDS // 60)
    return TelegramBotAPI.wrap_blockquote(
        f"{to_small_caps('welcome')} {first_name} 🌹\n\n"
        f"{to_small_caps('this is the fastest auto link bypass bot ∆')}\n\n"
        f"⚡ <b>{to_small_caps('providerbotz engine')}</b>\n"
        f"{to_small_caps('send any supported shortener link below to bypass instantly.')}\n\n"
        f"📢 <b>{to_small_caps('official updates')}:</b> {FSUB_CHANNEL}\n"
        f"🗑 <i>{to_small_caps(f'bypassed link auto-deletes after {mins} minutes')}</i>"
    )


def build_about_text() -> str:
    mins = max(1, AUTO_DELETE_SECONDS // 60)
    return TelegramBotAPI.wrap_blockquote(
        f"ℹ️ <b>{to_small_caps('about')} ShortnerBypass</b>\n\n"
        f"• <b>Version:</b> <code>v{VERSION}</code>\n"
        f"• <b>Developer:</b> {DEVELOPER}\n"
        f"• <b>Engine:</b> ProviderBotz High-Speed Auto Bypass Engine\n"
        f"• <b>Bypass Auto-Delete:</b> {mins} minutes"
    )


def build_help_text() -> str:
    mins = max(1, AUTO_DELETE_SECONDS // 60)
    return TelegramBotAPI.wrap_blockquote(
        f"📖 <b>{to_small_caps('help guide')}</b>\n\n"
        f"1. Paste any supported shortener link or send <code>/bypass &lt;url&gt;</code>.\n"
        f"2. The bot resolves the destination link automatically at high speed.\n"
        f"3. Bypassed link messages auto-delete after <b>{mins} minutes</b>."
    )


def build_result_markup(final_url: str, orig_url: str) -> Dict[str, Any]:
    return {
        "inline_keyboard": [
            [{"text": "🔗 Open Bypassed Link", "url": final_url, "style": "success"}],
            [
                {"text": "🔄 Retry", "callback_data": f"retry:{orig_url[:40]}", "style": "primary"},
                {"text": "❌ Close", "callback_data": "cmd_close", "style": "danger"},
            ],
        ]
    }


# ══════════════════════════════════════════════════════════════
#  LINK BYPASS HANDLER & TELEGRAM BOT POLLING LOOP
# ══════════════════════════════════════════════════════════════
def _render_progress_bar(pct: int, tick: int, width: int = 12) -> str:
    """Renders a sleek animated progress bar with a pulsing head indicator."""
    clamped = max(0, min(100, int(pct)))
    filled = int(round((clamped / 100.0) * width))
    pulse_chars = ("◈", "◆", "❖", "✦")
    if filled >= width:
        return "▰" * width
    if filled <= 0:
        return pulse_chars[tick % len(pulse_chars)] + ("▱" * (width - 1))
    return ("▰" * (filled - 1)) + pulse_chars[tick % len(pulse_chars)] + ("▱" * (width - filled))


def build_progress_frame(job: BypassJob, tick: int, elapsed_sec: float) -> str:
    """Builds a rich real-time status card with animated progress bar and 4-step live checklist."""
    # Smoothly creep progress slightly while waiting on external engine without hitting 100% prematurely
    display_pct = job.progress_pct
    if job.stage_idx == 3:
        display_pct = min(95, max(display_pct, 72 + min(23, tick * 4)))
    elif job.stage_idx == 2:
        display_pct = min(69, max(display_pct, 52 + min(15, tick * 3)))
    elif job.stage_idx == 1:
        display_pct = min(46, max(display_pct, 30 + min(14, tick * 4)))

    spin_frames = ("🔄", "🔍", "🔓", "🚀", "✨")
    active_icon = spin_frames[tick % len(spin_frames)]

    try:
        host = (urlparse(job.url).hostname or "shortlink").lower()
        if host.startswith("www."):
            host = host[4:]
    except Exception:
        host = "shortlink"

    steps = [
        (0, "🔎", "link validated & cache scanned"),
        (1, "🌐", "direct redirects & headers traced"),
        (2, "🛡", "safety shield & engine routing"),
        (3, "🔓", "decoding & verifying destination"),
    ]

    step_lines: List[str] = []
    for idx, step_emoji, label in steps:
        if job.stage_idx > idx:
            step_lines.append(f"✅ {to_small_caps(label)}")
        elif job.stage_idx == idx:
            step_lines.append(f"{active_icon} <b>{to_small_caps(label)}</b>")
        else:
            step_lines.append(f"▫️ {step_emoji} <i>{to_small_caps(label)}</i>")

    attempt_badge = ""
    if job.attempt_num > 1 and job.total_attempts > 1:
        attempt_badge = f" · <i>{to_small_caps(f'node {job.attempt_num}/{job.total_attempts}')}</i>"

    bar = _render_progress_bar(display_pct, tick)
    return (
        f"⚡ <b>{to_small_caps('bypassing shortlink...')}</b>{attempt_badge}\n"
        f"🌐 <b>{to_small_caps('host')}:</b> <code>{html.escape(host)}</code>\n\n"
        f"<code>[{bar}]</code> <b>{display_pct}%</b> · ⏱ <code>{elapsed_sec:.1f}s</code>\n\n"
        + "\n".join(step_lines)
        + f"\n\n{active_icon} <i>{to_small_caps(job.stage_detail)}</i>"
    )


async def process_telegram_link(
    chat_id: int,
    user_id: int,
    target_url: str,
    reply_msg_id: Optional[int] = None,
    first_name: str = "Friend",
    username: Optional[str] = None,
) -> None:
    now = time.time()
    last_ts = _USER_LAST_REQUEST.get(user_id, 0.0)
    if now - last_ts < RATE_LIMIT_SECONDS:
        await bot_api.send_message(
            chat_id,
            f"⏳ <i>Please wait {RATE_LIMIT_SECONDS}s before sending another link.</i>",
            reply_to_message_id=reply_msg_id,
        )
        return
    _USER_LAST_REQUEST[user_id] = now

    t_start = time.time()
    job = engine.create_job(target_url)
    initial_text = build_progress_frame(job, tick=0, elapsed_sec=0.0)
    status_res = await bot_api.send_message(
        chat_id, initial_text, reply_to_message_id=reply_msg_id, auto_delete=False
    )
    status_msg_id = status_res.get("result", {}).get("message_id")

    stop_ticker = asyncio.Event()

    async def _ticker() -> None:
        tick = 1
        last_frame = initial_text
        while not stop_ticker.is_set():
            await asyncio.sleep(1.3)
            if stop_ticker.is_set():
                break
            if status_msg_id:
                frame = build_progress_frame(job, tick=tick, elapsed_sec=time.time() - t_start)
                if frame != last_frame:
                    last_frame = frame
                    try:
                        await bot_api.edit_message_text(chat_id, status_msg_id, frame)
                    except Exception:
                        pass
            tick += 1

    ticker_task = asyncio.create_task(_ticker())
    try:
        result = await execute_bypass_job(job.id)
    finally:
        stop_ticker.set()
        ticker_task.cancel()
        try:
            await ticker_task
        except (asyncio.CancelledError, Exception):
            pass
        engine.cleanup_job(job.id)

    mins = max(1, AUTO_DELETE_SECONDS // 60)
    if result.get("status") is True and result.get("url"):
        final_url = result["url"]
        dur = result.get("response_ms", "0ms")
        res_text = (
            f"⚡ <b>{to_small_caps('link bypassed successfully!')}</b>\n\n"
            f"🔗 <b>{to_small_caps('original link')}:</b>\n{html.escape(target_url)}\n\n"
            f"🎯 <b>{to_small_caps('bypassed link')}:</b>\n{html.escape(final_url)}\n\n"
            f"⏱ <b>{to_small_caps('time taken')}:</b> <code>{dur}</code>\n"
            f"🗑 <i>{to_small_caps(f'auto-deletes in {mins} minutes')}</i>"
        )
        markup = build_result_markup(final_url, target_url)
        delivered = False
        if status_msg_id:
            edit_res = await bot_api.edit_message_text(chat_id, status_msg_id, res_text, reply_markup=markup)
            if not edit_res.get("ok"):
                # Fallback: edit without URL button if Telegram rejects button URL
                fallback_mk = {
                    "inline_keyboard": [[{"text": "❌ Close", "callback_data": "cmd_close", "style": "danger"}]]
                }
                edit_res = await bot_api.edit_message_text(chat_id, status_msg_id, res_text, reply_markup=fallback_mk)
            delivered = bool(edit_res.get("ok"))
            if delivered:
                schedule_auto_delete(chat_id, status_msg_id, AUTO_DELETE_SECONDS)
        if not delivered:
            send_res = await bot_api.send_message(chat_id, res_text, reply_markup=markup, auto_delete=True)
            if not send_res.get("ok"):
                await bot_api.send_message(chat_id, res_text, auto_delete=True)
        asyncio.create_task(log_bypass_event(user_id, first_name, username, target_url, final_url, dur, str(result.get("source", "Engine"))))
    else:
        err = sanitize_engine_names(result.get("message"))
        err_text = (
            f"❌ <b>{to_small_caps('bypass failed!')}</b>\n\n"
            f"⚠️ <i>{html.escape(err)}</i>\n\n"
            f"🔗 <b>{to_small_caps('original link')}:</b>\n{html.escape(target_url)}"
        )
        err_markup = {
            "inline_keyboard": [
                [
                    {"text": "🔄 Retry", "callback_data": f"retry:{target_url[:40]}", "style": "primary"},
                    {"text": "❌ Close", "callback_data": "cmd_close", "style": "danger"},
                ]
            ]
        }
        delivered = False
        if status_msg_id:
            edit_res = await bot_api.edit_message_text(chat_id, status_msg_id, err_text, reply_markup=err_markup)
            delivered = bool(edit_res.get("ok"))
        if not delivered:
            await bot_api.send_message(chat_id, err_text, reply_markup=err_markup, auto_delete=False)


# ══════════════════════════════════════════════════════════════
#  ADMIN BROADCAST SYSTEM (PUBLIC BOT API + DELIVERY STATS)
# ══════════════════════════════════════════════════════════════
_BROADCAST_ACTIVE: bool = False
_BROADCAST_CANCEL: bool = False


async def run_admin_broadcast(
    admin_chat_id: int,
    admin_user_id: int,
    text_body: Optional[str] = None,
    reply_from_chat_id: Optional[int] = None,
    reply_msg_id: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Broadcasts an announcement to all active users via Public Bot API (never touches Telethon userbot).
    Supports inline text OR replying to any message (photo/video/document/text/poll) via copyMessage.
    Tracks live delivery stats, handles 429 retry_after, and automatically prunes blocked/deactivated users.
    """
    global _BROADCAST_ACTIVE, _BROADCAST_CANCEL

    if _BROADCAST_ACTIVE:
        await bot_api.send_message(admin_chat_id, "⏳ <b>A broadcast is already running.</b> Wait for it to finish or cancel it first.")
        return {"ok": False, "error": "already_running"}

    targets = sorted(_REGISTERED_USERS)
    if not targets:
        await bot_api.send_message(admin_chat_id, "ℹ️ <b>No active users found to broadcast to yet.</b>")
        return {"ok": False, "error": "no_users"}

    _BROADCAST_ACTIVE = True
    _BROADCAST_CANCEL = False
    t0 = time.time()

    total = len(targets)
    sent = 0
    blocked = 0
    failed = 0
    dead_ids: Set[int] = set()
    is_copy = bool(reply_from_chat_id and reply_msg_id)
    announcement_html = f"📢 <b>{to_small_caps('announcement')}</b>\n\n{html.escape(text_body or '')}" if not is_copy else ""

    cancel_mk = {
        "inline_keyboard": [[{"text": "🛑 Cancel Broadcast", "callback_data": "cmd_cancel_broadcast", "style": "danger"}]]
    }

    def _build_status_text(done: int, finished: bool = False, cancelled: bool = False) -> str:
        pct = int((done / total) * 100) if total else 100
        bar = _render_progress_bar(pct, done)
        elapsed = time.time() - t0
        rate = (sent / done * 100.0) if done else 0.0
        if finished and cancelled:
            header = f"🛑 <b>{to_small_caps('broadcast cancelled')}</b>"
        elif finished:
            header = f"✅ <b>{to_small_caps('broadcast completed')}</b>"
        else:
            header = f"📢 <b>{to_small_caps('broadcasting announcement...')}</b>"
        mode_lbl = "Media / Reply Copy" if is_copy else "Text Announcement"
        return (
            f"{header}\n"
            f"📦 <b>Mode:</b> <code>{mode_lbl}</code>\n\n"
            f"<code>[{bar}]</code> <b>{pct}%</b> ({done}/{total})\n\n"
            f"• 👥 <b>Total Users:</b> <code>{total}</code>\n"
            f"• ✅ <b>Delivered:</b> <code>{sent}</code> ({rate:.1f}%)\n"
            f"• 🚫 <b>Blocked / Pruned:</b> <code>{blocked}</code>\n"
            f"• ❌ <b>Failed:</b> <code>{failed}</code>\n"
            f"• ⏱ <b>Elapsed:</b> <code>{elapsed:.1f}s</code>"
        )

    status_res = await bot_api.send_message(admin_chat_id, _build_status_text(0), reply_markup=cancel_mk)
    status_mid = status_res.get("result", {}).get("message_id")
    last_edit_ts = time.time()

    try:
        for idx, uid in enumerate(targets, start=1):
            if _BROADCAST_CANCEL:
                break

            # Send via copyMessage (reply) or sendMessage (inline text) with automatic 429 retry
            for attempt in range(2):
                if is_copy:
                    res = await bot_api.copy_message(uid, reply_from_chat_id, reply_msg_id)  # type: ignore[arg-type]
                else:
                    res = await bot_api.send_message(uid, announcement_html, auto_delete=False)

                if res.get("ok"):
                    sent += 1
                    break

                err_code = res.get("error_code")
                desc = str(res.get("description", "")).lower()

                if err_code == 429 and attempt == 0:
                    retry_after = int(res.get("parameters", {}).get("retry_after", 5) or 5)
                    await asyncio.sleep(min(60, retry_after) + 1)
                    continue

                if err_code == 403 or "blocked" in desc or "deactivated" in desc or "user not found" in desc or "chat not found" in desc:
                    blocked += 1
                    dead_ids.add(uid)
                else:
                    failed += 1
                break

            # Paced cleanly (~20 msgs/sec, well inside Telegram Bot API's 30 msgs/sec limit)
            await asyncio.sleep(0.05)

            now = time.time()
            if status_mid and (idx % 15 == 0 or (now - last_edit_ts) >= 3.0) and idx < total:
                last_edit_ts = now
                try:
                    await bot_api.edit_message_text(admin_chat_id, status_mid, _build_status_text(idx), reply_markup=cancel_mk)
                except Exception:
                    pass
    finally:
        was_cancelled = _BROADCAST_CANCEL
        _BROADCAST_ACTIVE = False
        _BROADCAST_CANCEL = False

    pruned = remove_registered_users(dead_ids)
    processed = sent + blocked + failed
    final_report = _build_status_text(processed, finished=True, cancelled=was_cancelled)
    close_mk = {"inline_keyboard": [[{"text": "❌ Close", "callback_data": "cmd_close", "style": "danger"}]]}

    if status_mid:
        edit_res = await bot_api.edit_message_text(admin_chat_id, status_mid, final_report, reply_markup=close_mk)
        if not edit_res.get("ok"):
            await bot_api.send_message(admin_chat_id, final_report, reply_markup=close_mk)
    else:
        await bot_api.send_message(admin_chat_id, final_report, reply_markup=close_mk)

    asyncio.create_task(
        send_log_channel(
            f"📢 <b>Admin Broadcast {'Cancelled' if was_cancelled else 'Completed'}</b>\n\n"
            f"• 👮 <b>Admin:</b> <code>{admin_user_id}</code>\n"
            f"• 👥 <b>Targeted:</b> <code>{total}</code> · ✅ <b>Delivered:</b> <code>{sent}</code>\n"
            f"• 🚫 <b>Blocked/Pruned:</b> <code>{blocked}</code> (removed {pruned}) · ❌ <b>Failed:</b> <code>{failed}</code>\n"
            f"• ⏱ <b>Duration:</b> <code>{time.time() - t0:.1f}s</code>"
        )
    )
    return {
        "ok": True,
        "total": total,
        "sent": sent,
        "blocked": blocked,
        "pruned": pruned,
        "failed": failed,
        "cancelled": was_cancelled,
    }


async def run_bot_polling() -> None:
    global BOT_TOKEN, bot_api, _BROADCAST_CANCEL
    offset = 0

    if BOT_TOKEN:
        await bot_api.request("deleteWebhook", {"drop_pending_updates": False})
        ok, info = await bot_api.verify()
        if ok:
            logger.info(f"Telegram Bot online: @{info}")
        else:
            logger.warning(f"Telegram BOT_TOKEN notice: {info}")

    while True:
        token = os.environ.get("BOT_TOKEN", "").strip() or read_file_safe("token.txt")
        if not token:
            logger.info("Waiting for BOT_TOKEN in .env or token.txt...")
            await asyncio.sleep(15)
            continue

        if bot_api.token != token:
            bot_api = TelegramBotAPI(token)
            BOT_TOKEN = token
            ok, info = await bot_api.verify()
            if ok:
                logger.info(f"Telegram Bot updated & online: @{info}")

        try:
            res = await bot_api.request("getUpdates", {"offset": offset, "timeout": 20})
            if not res.get("ok"):
                await asyncio.sleep(15 if res.get("error_code") == 401 else 4)
                continue

            for update in res.get("result", []):
                offset = update["update_id"] + 1

                # ── 1. Incoming Message ──
                if "message" in update:
                    msg = update["message"]
                    chat_id = msg["chat"]["id"]
                    msg_id = msg.get("message_id")
                    user = msg.get("from", {})
                    user_id = user.get("id")
                    raw_first_name = user.get("first_name", "Friend")
                    first_name = html.escape(raw_first_name)
                    username = user.get("username")
                    text = (msg.get("text") or msg.get("caption") or "").strip()

                    is_new = register_user(user_id)
                    if is_new and user_id:
                        asyncio.create_task(
                            send_log_channel(
                                f"🆕 <b>New User Started Bot</b>\n• 👤 <a href=\"tg://user?id={user_id}\">{first_name}</a> [<code>{user_id}</code>]"
                                + (f" (@{html.escape(username)})" if username else "")
                            )
                        )

                    admin = is_admin_user(user_id)

                    # Handle active Admin phone/OTP/2FA/paste StringSession step FIRST
                    if admin and user_id in ADMIN_SESSION_FLOW:
                        handled = await handle_admin_session_step(chat_id, user_id, text, msg_id)
                        if handled:
                            continue

                    cmd = text.split()[0].lower().split("@")[0] if text.startswith("/") else ""

                    # Direct StringSession paste strictly for Admin ONLY
                    if admin and len(text) > 100 and text.startswith("1") and not text.startswith("http"):
                        if msg_id:
                            await bot_api.delete_message(chat_id, msg_id)
                        wait_m = await bot_api.send_message(chat_id, "🔄 <b>Connecting Userbot...</b>")
                        w_mid = wait_m.get("result", {}).get("message_id")
                        ok, info = await restart_userbot(text)
                        reply_txt = f"✅ <b>Connected:</b> <code>{html.escape(info)}</code>" if ok else f"❌ <b>Failed:</b> {html.escape(info)}"
                        if w_mid:
                            await bot_api.edit_message_text(chat_id, w_mid, reply_txt)
                        continue

                    if cmd == "/start":
                        start_text = build_start_text(first_name)
                        markup = build_start_markup(user_id)
                        sent_ok = False
                        if START_IMAGE_URL:
                            p_res = await bot_api.send_photo(
                                chat_id, START_IMAGE_URL, caption=start_text, reply_markup=markup, auto_delete=False
                            )
                            sent_ok = bool(p_res.get("ok"))
                        if not sent_ok:
                            await bot_api.send_message(chat_id, start_text, reply_markup=markup, auto_delete=False)

                    elif cmd == "/help":
                        await bot_api.send_message(chat_id, build_help_text(), auto_delete=False)

                    elif cmd == "/about":
                        await bot_api.send_message(chat_id, build_about_text(), auto_delete=False)

                    elif cmd in ("/stats", "/users"):
                        if not admin:
                            await bot_api.send_message(chat_id, "⛔ <b>Admin only command.</b>")
                            continue
                        per_min, per_hour = engine.send_counts()
                        cd_rem = max(0, int(engine.flood_until - time.time()))
                        safety_badge = f"⏳ Cooldown ({cd_rem}s)" if cd_rem > 0 else "🟢 Safe & Active"
                        await bot_api.send_message(
                            chat_id,
                            f"📊 <b>{to_small_caps('bot statistics')} (v{VERSION})</b>\n\n"
                            f"• 🤖 <b>Userbot:</b> {'🟢 Online' if engine.connected else '🔴 Offline'}\n"
                            f"• 🛡 <b>Account Shield:</b> {safety_badge}\n"
                            f"• 📨 <b>Userbot Sends:</b> <code>{per_min}/{USERBOT_MAX_PER_MIN}</code> (1m) · <code>{per_hour}/{USERBOT_MAX_PER_HOUR}</code> (1h)\n"
                            f"• ⚡ <b>Active Bots:</b> <code>{len(engine.bot_targets)}/{len(get_configured_bots())}</code> (max 3)\n"
                            f"• 👥 <b>Active Groups:</b> <code>{len(engine.group_targets)}/{len(get_configured_groups())}</code> (max 2)\n"
                            f"• 📢 <b>Logs Channel:</b> <code>{html.escape(str(LOGS_CHANNEL_ID or 'Not set'))}</code>\n"
                            f"• 👤 <b>Users:</b> <code>{len(_REGISTERED_USERS)}</code>\n"
                            f"• 🔗 <b>Bypasses:</b> <code>{engine.total_bypasses}</code> (✅ {engine.successful_bypasses} / ❌ {engine.failed_bypasses} / ⚡ {engine.cache_hits} cached)",
                            reply_markup={"inline_keyboard": [[{"text": "❌ Close", "callback_data": "cmd_close", "style": "danger"}]]},
                        )

                    elif cmd in ("/broadcast", "/bcast"):
                        if not admin:
                            await bot_api.send_message(chat_id, "⛔ <b>Access denied.</b> Only Admin IDs can broadcast announcements.")
                            continue
                        reply_msg = msg.get("reply_to_message")
                        parts = text.split(None, 1)
                        bcast_text = parts[1].strip() if len(parts) > 1 else ""
                        if reply_msg and reply_msg.get("message_id"):
                            asyncio.create_task(
                                run_admin_broadcast(
                                    chat_id,
                                    user_id,
                                    reply_from_chat_id=chat_id,
                                    reply_msg_id=reply_msg["message_id"],
                                )
                            )
                        elif bcast_text:
                            asyncio.create_task(run_admin_broadcast(chat_id, user_id, text_body=bcast_text))
                        else:
                            await bot_api.send_message(
                                chat_id,
                                f"📢 <b>{to_small_caps('admin broadcast usage')}</b>\n\n"
                                f"1. Send <code>/broadcast Your announcement message</code>\n"
                                f"2. Or <b>reply</b> to any message (photo, video, text, poll) with <code>/broadcast</code>.\n\n"
                                f"• 👥 <b>Active Users:</b> <code>{len(_REGISTERED_USERS)}</code>",
                            )

                    elif cmd in ("/gensession", "/generatesession", "/sessiongen"):
                        if not admin:
                            await bot_api.send_message(chat_id, "⛔ <b>Access denied.</b> Only Admin IDs can generate StringSessions.")
                            continue
                        await cleanup_admin_flow(user_id)
                        ADMIN_SESSION_FLOW[user_id] = {"step": "PHONE", "client": None}
                        await bot_api.send_message(
                            chat_id,
                            "📱 <b>Generate Telethon StringSession (Mobile Number)</b>\n\n"
                            "Send your Telegram mobile number with country code (example: <code>+919876543210</code>).\n\n"
                            "<i>Your phone number, OTP, and 2FA messages are deleted automatically. Send /cancel to abort.</i>",
                            reply_markup={"inline_keyboard": [[{"text": "❌ Cancel", "callback_data": "cmd_cancel_flow", "style": "danger"}]]},
                        )

                    elif cmd in ("/setsession", "/session"):
                        if not admin:
                            await bot_api.send_message(chat_id, "⛔ <b>Access denied.</b> Only Admin IDs can update StringSession.")
                            continue
                        parts = text.split(None, 1)
                        if len(parts) > 1:
                            if msg_id:
                                await bot_api.delete_message(chat_id, msg_id)
                            ok, info = await restart_userbot(parts[1].strip())
                            await bot_api.send_message(chat_id, f"{'✅' if ok else '❌'} <code>{html.escape(info)}</code>")
                        else:
                            await cleanup_admin_flow(user_id)
                            ADMIN_SESSION_FLOW[user_id] = {"step": "PASTE", "client": None}
                            await bot_api.send_message(
                                chat_id,
                                "📋 <b>Paste Telethon StringSession</b>\n\nSend your StringSession now (or /cancel):",
                                reply_markup={"inline_keyboard": [[{"text": "❌ Cancel", "callback_data": "cmd_cancel_flow", "style": "danger"}]]},
                            )

                    elif cmd == "/bypass":
                        parts = text.split(None, 1)
                        m_url = re.search(r'https?://[^\s\n\)\]>"\']+', parts[1]) if len(parts) > 1 else None
                        if m_url:
                            asyncio.create_task(process_telegram_link(chat_id, user_id, m_url.group(0), msg_id, raw_first_name, username))
                        else:
                            await bot_api.send_message(chat_id, "Usage: <code>/bypass https://example.com/short</code>")

                    else:
                        m_url = re.search(r'https?://[^\s\n\)\]>"\']+', text)
                        if m_url:
                            asyncio.create_task(process_telegram_link(chat_id, user_id, m_url.group(0), msg_id, raw_first_name, username))

                # ── 2. Callback Button Click ──
                elif "callback_query" in update:
                    cq = update["callback_query"]
                    cq_id = cq["id"]
                    data = cq.get("data", "")
                    msg = cq.get("message", {})
                    chat_id = msg.get("chat", {}).get("id")
                    mid = msg.get("message_id")
                    user = cq.get("from", {})
                    user_id = user.get("id")
                    raw_first_name = user.get("first_name", "Friend")
                    username = user.get("username")
                    admin = is_admin_user(user_id)

                    if data in ("cmd_gen_phone", "cmd_paste_session") and not admin:
                        await bot_api.answer_callback_query(cq_id, "⛔ Admin only!", show_alert=True)
                        continue

                    await bot_api.answer_callback_query(cq_id)

                    if data == "cmd_gen_phone":
                        await cleanup_admin_flow(user_id)
                        ADMIN_SESSION_FLOW[user_id] = {"step": "PHONE", "client": None}
                        await bot_api.send_message(
                            chat_id,
                            "📱 <b>Generate StringSession via Mobile Number</b>\n\n"
                            "Send your Telegram phone number with country code (e.g. <code>+919876543210</code>):",
                            reply_markup={"inline_keyboard": [[{"text": "❌ Cancel", "callback_data": "cmd_cancel_flow", "style": "danger"}]]},
                        )

                    elif data == "cmd_paste_session":
                        await cleanup_admin_flow(user_id)
                        ADMIN_SESSION_FLOW[user_id] = {"step": "PASTE", "client": None}
                        await bot_api.send_message(
                            chat_id,
                            "📋 <b>Paste StringSession:</b> Send your Telethon StringSession now (or /cancel):",
                            reply_markup={"inline_keyboard": [[{"text": "❌ Cancel", "callback_data": "cmd_cancel_flow", "style": "danger"}]]},
                        )

                    elif data == "cmd_cancel_flow":
                        await cleanup_admin_flow(user_id)
                        if chat_id and mid:
                            await bot_api.edit_message_text(chat_id, mid, "❌ <b>Session setup cancelled.</b>")

                    elif data == "cmd_help":
                        back_mk = {"inline_keyboard": [[{"text": "🔙 Back", "callback_data": "cmd_back_start", "style": "primary"}]]}
                        is_photo_msg = bool(msg.get("photo"))
                        if chat_id and mid:
                            if is_photo_msg:
                                await bot_api.edit_message_caption(chat_id, mid, build_help_text(), reply_markup=back_mk)
                            else:
                                await bot_api.edit_message_text(chat_id, mid, build_help_text(), reply_markup=back_mk)

                    elif data == "cmd_about":
                        back_mk = {"inline_keyboard": [[{"text": "🔙 Back", "callback_data": "cmd_back_start", "style": "primary"}]]}
                        is_photo_msg = bool(msg.get("photo"))
                        if chat_id and mid:
                            if is_photo_msg:
                                await bot_api.edit_message_caption(chat_id, mid, build_about_text(), reply_markup=back_mk)
                            else:
                                await bot_api.edit_message_text(chat_id, mid, build_about_text(), reply_markup=back_mk)

                    elif data == "cmd_back_start":
                        st_txt = build_start_text(html.escape(raw_first_name))
                        st_mk = build_start_markup(user_id)
                        is_photo_msg = bool(msg.get("photo"))
                        if chat_id and mid:
                            if is_photo_msg:
                                await bot_api.edit_message_caption(chat_id, mid, st_txt, reply_markup=st_mk)
                            else:
                                await bot_api.edit_message_text(chat_id, mid, st_txt, reply_markup=st_mk)

                    elif data == "cmd_cancel_broadcast":
                        if not admin:
                            await bot_api.answer_callback_query(cq_id, "⛔ Admin only!", show_alert=True)
                            continue
                        _BROADCAST_CANCEL = True
                        await bot_api.answer_callback_query(cq_id, "🛑 Stopping broadcast...")

                    elif data == "cmd_close":
                        if chat_id and mid:
                            await bot_api.delete_message(chat_id, mid)

                    elif data.startswith("retry:"):
                        retry_url = data.split("retry:", 1)[1]
                        if retry_url.startswith(("http://", "https://")):
                            asyncio.create_task(process_telegram_link(chat_id, user_id, retry_url, mid, raw_first_name, username))

        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error(f"Polling error: {exc}")
            await asyncio.sleep(3)


# ══════════════════════════════════════════════════════════════
#  LIGHTWEIGHT HEALTH PROBE (BOTIFYHOST / RENDER COMPATIBILITY)
# ══════════════════════════════════════════════════════════════
class _HealthHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass

    def do_HEAD(self) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()

    def do_GET(self) -> None:
        body = json.dumps({
            "status": "ok",
            "service": "ShortnerBypass",
            "version": VERSION,
            "bot_online": bot_api.online,
            "userbot_connected": engine.connected,
            "active_bots": len(engine.bot_targets),
            "active_groups": len(engine.group_targets),
            "auto_delete_seconds": AUTO_DELETE_SECONDS,
        }).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def start_health_server() -> None:
    if not ENABLE_HEALTH_SERVER:
        return

    def _serve() -> None:
        try:
            server = ThreadingHTTPServer(("0.0.0.0", HEALTH_PORT), _HealthHandler)
            logger.info(f"Health probe active on port {HEALTH_PORT}")
            server.serve_forever()
        except Exception as exc:
            logger.warning(f"Health probe notice: {exc}")

    threading.Thread(target=_serve, daemon=True, name="HealthServer").start()


# ══════════════════════════════════════════════════════════════
#  MAIN ENTRYPOINT
# ══════════════════════════════════════════════════════════════
async def main_async() -> None:
    global GLOBAL_ASYNC_LOOP
    GLOBAL_ASYNC_LOOP = asyncio.get_running_loop()

    if TELEGRAM_API_ID and TELEGRAM_API_HASH and TELEGRAM_SESSION:
        logger.info("Connecting Telethon Userbot...")
        ok, info = await restart_userbot(TELEGRAM_SESSION)
        if not ok:
            logger.warning(f"Userbot notice: {info}")

    asyncio.create_task(run_bot_polling())
    await asyncio.sleep(0.4)

    print(
        f"""
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
ProviderBotz Auto Bypass Bot (v{VERSION})
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Configured Bots  : {len(get_configured_bots())}/3 {get_configured_bots()}
Configured Groups: {len(get_configured_groups())}/2 {get_configured_groups()}
Admin IDs        : {sorted(ADMIN_IDS) if ADMIN_IDS else 'NOT SET (set OWNER_ID)'}
Logs Channel     : {LOGS_CHANNEL_ID or 'Not set'}
Auto-Delete      : {AUTO_DELETE_SECONDS}s ({AUTO_DELETE_SECONDS // 60} min)
Public Bot API   : {'online (@' + bot_api.verified_username + ')' if bot_api.online else 'waiting for BOT_TOKEN'}
Userbot Engine   : {'connected (' + engine.account_label + ')' if engine.connected else 'standby (Admin: /gensession)'}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━
""",
        flush=True,
    )

    while True:
        await asyncio.sleep(3600)


def _handle_shutdown(signum: int, frame: Any) -> None:
    logger.info(f"Received signal {signum}. Stopping ShortnerBypass cleanly...")
    if engine.client and GLOBAL_ASYNC_LOOP and GLOBAL_ASYNC_LOOP.is_running():
        try:
            GLOBAL_ASYNC_LOOP.create_task(engine.client.disconnect())
        except Exception:
            pass
    sys.exit(0)


try:
    signal.signal(signal.SIGTERM, _handle_shutdown)
    signal.signal(signal.SIGINT, _handle_shutdown)
except Exception:
    pass


if __name__ == "__main__":
    start_health_server()
    try:
        asyncio.run(main_async())
    except (KeyboardInterrupt, SystemExit):
        logger.info("ShortnerBypass stopped.")
