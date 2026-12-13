# Multi-Provider & OpenAI Setup

By default, this bot runs with only **Anthropic** enabled (`ENABLED_PROVIDERS = ["anthropic"]` in `config.py`). Follow this guide to enable **OpenAI** (either alongside Anthropic or on its own), use prefix-based provider switching, or use OpenAI Vision features.

## 1. Enable Providers in `config.py`

Update `ENABLED_PROVIDERS` in `config.py`:

```python
# Enable both Anthropic and OpenAI
ENABLED_PROVIDERS = ["anthropic", "openai"]

# Or OpenAI only
# ENABLED_PROVIDERS = ["openai"]
```

Only providers listed in `ENABLED_PROVIDERS`:
- Initialize their SDK client and read their API key/model environment variables on startup.
- Are accepted by `AI_PROVIDER`.
- Are active for in-message prefix switching (`o:`, `a:`, `c:`).

## 2. Environment Variables

When `"openai"` is enabled, set:
- `OPENAI_API_KEY`: Your OpenAI API key (required when `"openai"` is enabled)
- `OPENAI_MODEL`: Model name or Azure deployment handle (optional; defaults to `gpt-5`)
  - Notes from `ai_providers/open_ai_provider.py`:
    - `o1` models convert system messages to `assistant` messages and use `max_output_tokens`.
    - `gpt-4.1` and `gpt-5-chat` use legacy Chat Completions instead of the Responses API.
- `AI_PROVIDER`: Default provider when no prefix is given (`"openai"` or `"anthropic"`).
  - Required when multiple providers are listed in `ENABLED_PROVIDERS`.
  - Optional when only one provider is enabled (defaults to that provider).

Example (`~/.bashrc` or `~/.zshrc`):
```bash
export TELEGRAM_LLM_BOT_TOKEN="<your_bot_token>"
export ALLOWED_USER_IDS="123,456"
export AI_PROVIDER="anthropic"          # or "openai"

# Anthropic
export ANTHROPIC_API_KEY="<your_anthropic_key>"
export ANTHROPIC_MODEL="claude-3-5-sonnet-latest"

# OpenAI
export OPENAI_API_KEY="<your_openai_key>"
export OPENAI_MODEL="gpt-5"             # optional
```

## 3. On-the-Fly Provider Switching

When multiple providers are enabled in `ENABLED_PROVIDERS`, you can switch the active provider by starting a text message with a case-insensitive prefix:
- `o:` (or Cyrillic `о:`) → OpenAI
- `a:` / `c:` (or Cyrillic `а:` / `с:`) → Anthropic

Note: The selected provider is currently shared across users in `main.py` (`SELECTED_PROVIDER`). If a provider is not in `ENABLED_PROVIDERS`, its prefixes are ignored and left untouched in your message text.

## 4. Vision Support (OpenAI)

Image handling in `main.py` (`handle_photo_message` and `handle_image_document_message`) prepares OpenAI-style `image_url` content blocks:
- Accepts a single photo or image document (PNG/JPEG); optional caption is included in the prompt.
- Resizes images in `utils/images.py` to meet OpenAI Vision limits (long side ≤ 2000 px, short side ≤ 768 px) and encodes as a base64 data URL.
- Rejects albums (media groups) when `MAX_IMAGES_PER_MESSAGE = 1` in `config.py`.
- Rejects files exceeding `MAX_IMAGE_SIZE_MB` (default `30` MB in `main.py`).

## 5. Multi-Provider Troubleshooting

- `ValueError: AI_PROVIDER '...' is disabled`: Your `AI_PROVIDER` env var points to a provider not listed in `ENABLED_PROVIDERS`. Either update `AI_PROVIDER`, unset it (when only one provider is enabled), or add that provider to `ENABLED_PROVIDERS`.
- `ValueError: AI_PROVIDER must be set when multiple providers are enabled`: Set `AI_PROVIDER` to `"openai"` or `"anthropic"` when both are enabled.
- `AI provider '...' is disabled` in chat: A disabled provider was requested directly; add it to `ENABLED_PROVIDERS` if you want to allow it.
- OpenAI API errors: Verify `OPENAI_API_KEY` and `OPENAI_MODEL`.
