import copy
import os
import anthropic
from config import is_provider_enabled


def build_model_handle():
    handle = os.environ["ANTHROPIC_MODEL"]  # e.g. "claude-3-5-sonnet"
    return handle


def build_client():
    key = os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_LINKED_KEY")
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


def extract_text_from_content(content_blocks) -> str:
    """Extract and join text blocks from an Anthropic response, skipping non-text blocks."""
    text_parts = []
    for block in content_blocks or []:
        block_type = getattr(block, "type", None)
        block_text = getattr(block, "text", None)
        if isinstance(block_text, str) and block_type in (None, "text"):
            text_parts.append(block_text)
    answer = "\n".join(text_parts).strip()
    if not answer:
        answer = "<non textual answer, not supported yet>"
    return answer


def extract_image_url_value(image_url_field) -> str:
    """Extract a URL string from an OpenAI-style image_url field."""
    url = ""
    if isinstance(image_url_field, dict):
        url = image_url_field.get("url") or image_url_field.get("image_url") or ""
    elif isinstance(image_url_field, str):
        url = image_url_field
    if not isinstance(url, str) or not url.strip():
        raise ValueError("Invalid or missing image_url value.")
    return url.strip()


def parse_data_url_image(data_url: str) -> dict:
    """Parse a base64 image data URL into an Anthropic image source dict."""
    if "," not in data_url:
        raise ValueError("Malformed image data URL: missing comma separator.")
    header, b64_data = data_url.split(",", 1)
    lowered_header = header.lower()
    if not lowered_header.startswith("data:") or not lowered_header.endswith(";base64"):
        raise ValueError("Unsupported image data URL encoding; expected base64.")
    media_type = lowered_header[len("data:") : -len(";base64")].strip()
    if media_type == "image/jpg":
        media_type = "image/jpeg"
    if not media_type or not b64_data:
        raise ValueError("Image data URL must include media type and base64 payload.")
    return {"type": "base64", "media_type": media_type, "data": b64_data}


def convert_image_url_block(block: dict) -> dict:
    """Convert an OpenAI-style image_url block into an Anthropic image block."""
    url = extract_image_url_value(block.get("image_url"))
    lowered_url = url.lower()
    if lowered_url.startswith("data:"):
        source = parse_data_url_image(url)
    elif lowered_url.startswith(("http://", "https://")):
        source = {"type": "url", "url": url}
    else:
        raise ValueError("Unsupported image URL scheme for Anthropic.")
    return {"type": "image", "source": source}


def convert_content_block_for_anthropic(block):
    """Convert a single message content block into Anthropic's expected schema."""
    if isinstance(block, dict) and block.get("type") == "image_url":
        return convert_image_url_block(block)
    if isinstance(block, dict):
        return copy.deepcopy(block)
    return block


def convert_message_for_anthropic(message: dict) -> dict:
    """Return a non-mutated copy of message formatted for Anthropic Messages API."""
    content = message.get("content")
    if isinstance(content, list):
        converted_content = [convert_content_block_for_anthropic(item) for item in content]
    else:
        converted_content = content
    return {**message, "content": converted_content}


def ask_anthropic(messages, max_length):
    system_message, raw_clean_messages = extract_and_remove_system_message(messages)
    clean_messages = [convert_message_for_anthropic(m) for m in raw_clean_messages]

    request_kwargs = {
        "model": MODEL,
        "max_tokens": max_length,
        "messages": clean_messages,
    }
    if system_message is not None:
        request_kwargs["system"] = system_message

    message = CLIENT.messages.create(**request_kwargs)
    return extract_text_from_content(getattr(message, "content", None))
