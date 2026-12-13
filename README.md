# Telegram LLM Bot

A minimal Telegram bot that lets a small, whitelisted group chat with an LLM (configured for **Anthropic Claude** out of the box). It supports:
- Text conversations (multi-message history per user)
- Simple rate limiting and access control by Telegram user IDs
- Optional multi-provider support (OpenAI + prefix switching) — see [Multi-Provider & OpenAI Setup](docs/multi-provider.md)

## Features
- Whitelist access: only specified Telegram user IDs can use the bot
- Anthropic integration (Claude Messages API) enabled by default in `config.py`
- Per-user conversation history (keeps up to `MAX_MESSAGES_NUM` messages)
- Simple UI: `/start` shows an inline button; replies are concise by default (system prompt is in German)

## Requirements
- Python 3.12+
- A Telegram Bot token (via BotFather: https://t.me/botfather)
- An Anthropic API key and model name

*(Want to enable OpenAI instead, or run both providers side-by-side? See [Multi-Provider & OpenAI Setup](docs/multi-provider.md).)*

## Environment Variables
Set the following environment variables before running.

Required for the default Anthropic setup:
- `TELEGRAM_LLM_BOT_TOKEN`: Telegram Bot token from BotFather
- `ALLOWED_USER_IDS`: Comma-separated Telegram user IDs who can access the bot, e.g. `123,456,789`
- `ANTHROPIC_API_KEY`: Your Anthropic API key
- `ANTHROPIC_MODEL`: Model name, e.g. `claude-sonnet-5-5`

Optional:
- `AI_PROVIDER`: Defaults automatically to `"anthropic"` when only Anthropic is enabled in `config.py` (`ENABLED_PROVIDERS`).

Example (`~/.bashrc` or `~/.zshrc`):
```bash
export TELEGRAM_LLM_BOT_TOKEN="<your_bot_token>"
export ALLOWED_USER_IDS="123,456"
export ANTHROPIC_API_KEY="<your_anthropic_key>"
export ANTHROPIC_MODEL="claude-sonnet-5-5"
```

## Installation
1) Clone the repository:
```bash
git clone https://github.com/RomanPlusPlus/telegram-llm-bot.git
cd telegram-llm-bot
```

2) (Optional) Create and activate a virtual environment:
```bash
python3 -m venv venv
source venv/bin/activate
```

3) Install dependencies:
```bash
pip install -r requirements.txt
```

## Configuration
- `config.py` defines:
  - `ENABLED_PROVIDERS` (default: `["anthropic"]`) – providers initialized on startup and accepted for routing/prefix switching. See [Multi-Provider & OpenAI Setup](docs/multi-provider.md) to enable OpenAI.
  - `MAX_IMAGES_PER_MESSAGE` (default: `1`) – if set to `1`, albums (media groups) are rejected.
- `main.py` contains:
  - `MAX_MESSAGES_NUM` (default: `100`) – how many messages of history to keep per user.
  - `MAX_IMAGE_SIZE_MB` (default: `30`) – hard limit for image size after download.
- `utils/images.py` implements image resizing and base64 data URL encoding.

## Testing
Run the unit and live tests with:
```bash
python3 -m unittest discover -s tests -v
```
- The live Anthropic test in `tests/test_anthropic_live.py` reads `ANTHROPIC_API_KEY` or `ANTHROPIC_LINKED_KEY` from `.env` (or your environment) and skips automatically if no key or `anthropic` package is available.

## Running
Basic run:
```bash
python3 main.py
```

Using `tmux` to keep it running in the background:
```bash
tmux new -s session_name
python3 main.py
# Detach: Ctrl+b, then d
# Reattach later: tmux attach -t session_name
```

## Usage
- Just send text messages; the bot maintains conversation history per user and replies in a short, helpful style by default.
- Access control: if your Telegram user ID is not in `ALLOWED_USER_IDS`, the bot replies with an unauthorized message and ignores your input.

## Troubleshooting
- `"No token provided"`: ensure `TELEGRAM_LLM_BOT_TOKEN` is set.
- Unauthorized messages referencing your `user_id`: add your ID to `ALLOWED_USER_IDS`.
- Startup error about `AI_PROVIDER` being disabled: unset `AI_PROVIDER` or set it to `"anthropic"` (or enable the provider in `config.py`; see [Multi-Provider & OpenAI Setup](docs/multi-provider.md)).
- Anthropic API errors: verify `ANTHROPIC_API_KEY` and `ANTHROPIC_MODEL`.

## Project Structure
- `main.py`: Telegram bot setup, handlers, message routing
- `config.py`: Enabled providers and basic configuration constants
- `ai_providers/anthropic_ai_provider.py`: Anthropic client and model handling
- `ai_providers/open_ai_provider.py`: OpenAI client and model handling (disabled by default)
- `ai_providers/rate_limited_ai_wrapper.py`: Provider selection and simple rate limiting
- `utils/images.py`: Vision utilities (resize, base64 data URL)
- `docs/multi-provider.md`: Guide for enabling OpenAI, prefix switching, and Vision

## License
See `LICENSE` for details.
