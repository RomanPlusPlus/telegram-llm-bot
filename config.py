# Global configuration for message handling

# Limit the number of images allowed per message
MAX_IMAGES_PER_MESSAGE = 1

# AI providers enabled for startup initialization, routing, and prefix switching.
# Supported values: "anthropic", "openai"
ENABLED_PROVIDERS = ["anthropic"]


def is_provider_enabled(provider_name: str) -> bool:
    """Return True if the given provider name is enabled in ENABLED_PROVIDERS."""
    enabled7 = False
    if isinstance(provider_name, str):
        normalized_target = provider_name.strip().lower()
        for enabled_provider in ENABLED_PROVIDERS:
            if (
                isinstance(enabled_provider, str)
                and enabled_provider.strip().lower() == normalized_target
            ):
                enabled7 = True
                break
    return enabled7


def filter_enabled_provider_indicators(
    all_indicators: dict[str, list[str]],
) -> dict[str, list[str]]:
    """Return a copy of all_indicators containing only enabled providers."""
    enabled_indicators = {}
    for provider, indicators in all_indicators.items():
        if is_provider_enabled(provider):
            enabled_indicators[provider] = indicators
    return enabled_indicators
