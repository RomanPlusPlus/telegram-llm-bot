import os
import anthropic
from config import is_provider_enabled


def build_model_handle():
    handle = os.environ["ANTHROPIC_MODEL"]  # e.g. "claude-3-5-sonnet"
    return handle


def build_client():
    key = os.environ.get("ANTHROPIC_API_KEY")
    client = anthropic.Anthropic(api_key=key)
    return client


if is_provider_enabled("anthropic"):
    MODEL = build_model_handle()
    CLIENT = build_client()
    print(f"Loaded Anthropic model: {MODEL}")
    print(f"Loaded Anthropic client: {CLIENT}")
else:
    MODEL = None
    CLIENT = None


def extract_and_remove_system_message(messages):
    system_message = None
    user_messages = []
    for message in messages:
        if message.get("role") == "system":
            system_message = message.get("content")
        else:
            user_messages.append(message)
    return system_message, user_messages


def ask_anthropic(messages, max_length):
    system_message, clean_messages = extract_and_remove_system_message(messages)

    request_kwargs = {
        "model": MODEL,
        "max_tokens": max_length,
        "messages": clean_messages,
    }
    if system_message is not None:
        request_kwargs["system"] = system_message

    message = CLIENT.messages.create(**request_kwargs)
    # answer = message.content
    # print("answer", answer)

    # The content is a list of TextBlock objects
    text_blocks = message.content

    # Extract text from the first TextBlock
    if text_blocks and hasattr(text_blocks[0], 'text'):
        answer = text_blocks[0].text
    else:
        answer = "<non textual answer, not supported yet>"  # or some default value

    return answer
