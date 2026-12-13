import os
import time
from functools import wraps
from collections import deque

from ai_providers.anthropic_ai_provider import ask_anthropic
from ai_providers.open_ai_provider import ask_open_ai
from config import ENABLED_PROVIDERS, is_provider_enabled

MAX_CALLS_PER_PERIOD = 10000
PERIOD_S = 60  # 1 min


def resolve_default_provider() -> str:
    """Resolve and validate the default AI provider against ENABLED_PROVIDERS."""
    if not ENABLED_PROVIDERS:
        raise ValueError("ENABLED_PROVIDERS must contain at least one provider.")
    env_provider = os.environ.get("AI_PROVIDER")
    if env_provider:
        normalized = env_provider.strip().lower()
        if not is_provider_enabled(normalized):
            raise ValueError(
                f"AI_PROVIDER '{env_provider}' is disabled. Enabled providers: {ENABLED_PROVIDERS}"
            )
        resolved = normalized
    elif len(ENABLED_PROVIDERS) == 1:
        resolved = ENABLED_PROVIDERS[0].strip().lower()
    else:
        raise ValueError(
            "AI_PROVIDER must be set when multiple providers are enabled."
        )
    return resolved


PROVIDER_FROM_ENV = resolve_default_provider()


class RateLimitExceededError(Exception):
    pass


def rate_limit(max_calls, period, stop_on_limit=True):
    calls = deque()
    
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            now = time.time()
            
            # Remove calls older than the period
            while calls and calls[0] <= now - period:
                calls.popleft()
            
            if len(calls) >= max_calls:
                if stop_on_limit:
                    raise RateLimitExceededError(f"Rate limit of {max_calls} calls per {period} seconds exceeded")
                else:
                    sleep_time = calls[0] - (now - period)
                    time.sleep(sleep_time)
            
            result = func(*args, **kwargs)
            calls.append(now)
            
            # Calculate and print the current rate
            current_rate = len(calls) / period * 60  # Convert to calls per min
            print(f"Current rate: {current_rate:.2f} calls/min")
            
            return result
        return wrapper
    return decorator


@rate_limit(max_calls=MAX_CALLS_PER_PERIOD, period=PERIOD_S, stop_on_limit=True)
def ask_gpt_multi_message(messages, max_length, user_defined_provider=None):
    try:

        if user_defined_provider is None:
            provider = PROVIDER_FROM_ENV
        else:
            provider = user_defined_provider.strip().lower()
        print(f"Using provider: {provider}")

        if not is_provider_enabled(provider):
            answer = f"AI provider '{provider}' is disabled."
        elif provider == "openai":
            answer = ask_open_ai(messages, max_length)
        elif provider == "anthropic":
            answer = ask_anthropic(messages, max_length)
        else:
            answer = f"unknown AI provider: {provider}"

        print(f"AI response: {answer}")
    except Exception as e:
        msg = f"Error while sending to AI provider: {e}"
        print(msg)
        answer = msg
    return answer


"""
def ask_gpt_single_message(prompt, sys_msg, max_length):
    print("Asking GPT...")

    try:
        completion = CLIENT.chat.completions.create(
            model=MODEL,
            messages=[
                {
                    "role": "system",
                    "content": sys_msg,
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
            max_tokens=max_length,
        )
        res = str(completion.choices[0].message.content)
        
    except Exception as e:
        res = f"Error: {e}"

    return res
"""

