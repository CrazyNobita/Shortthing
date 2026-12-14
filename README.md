# ShortnerBypass — Single-File Telegram Auto Link Bypass Bot

Fast, clean, single-file Telegram link bypass bot (`main.py`) built for **BotifyHost**:

- **All Config Inside `main.py`** — no web dashboard, no Mini App, no Cloudflare Tunnel.
- **3 Bypass Bots (DM) + 2 Bypass Groups** — concurrent dispatch so the fastest valid reply wins immediately.
- **Styled Telegram Buttons** — native `primary`, `success`, and `danger` colored inline buttons with automatic plain fallback if Telegram rejects button styles.
- **Admin-Only Phone StringSession Generator** — only configured `OWNER_ID` / `ADMIN_IDS` can generate a Telethon `StringSession` directly inside the bot using their mobile phone number (Phone -> OTP -> optional 2FA) or paste an existing session.
- **Dedicated Logs Channel** — posts permanent bypass logs, new user alerts, and session alerts to `LOGS_CHANNEL_ID` (falls back to `OWNER_ID` if unset).
- **5-Minute Auto-Delete** — all `/start`, `/help`, `/about`, bypass results, errors, and user messages auto-delete after `300` seconds (5 minutes).

---

## BotifyHost Setup

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` (or add environment variables in BotifyHost):
   - `BOT_TOKEN` — Telegram bot token from `@BotFather`
   - `OWNER_ID` — Your numeric Telegram Admin ID (required to unlock StringSession buttons & `/gensession`)
   - `ADMIN_IDS` — Optional extra comma-separated Admin IDs
   - `LOGS_CHANNEL_ID` — Channel ID (e.g. `-100...`) where your bot is Admin
   - `TELEGRAM_API_ID` & `TELEGRAM_API_HASH` — From `my.telegram.org`
   - `BYPASS_BOT_1`, `BYPASS_BOT_2`, `BYPASS_BOT_3` — Up to 3 bypass bot usernames
   - `BYPASS_GROUP_1`, `BYPASS_GROUP_2` — Up to 2 bypass group IDs or usernames
3. Run:
   ```bash
   python3 main.py
   ```
4. As Admin, tap **📱 Generate String (Mobile)** in `/start` (or run `/gensession`), enter your mobile number with country code, enter the OTP with spaces (e.g. `1 2 3 4 5`), and enter your 2FA password if enabled. The session saves automatically to `session.txt` and connects immediately.
