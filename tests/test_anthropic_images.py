import asyncio
import copy
import importlib
import os
import sys
import types
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _ensure_sdk_stubs():
    """Provide minimal SDK stubs only if optional dependencies are missing."""
    if "anthropic" not in sys.modules:
        try:
            import anthropic  # noqa: F401
        except ModuleNotFoundError:
            fake_mod = types.ModuleType("anthropic")
            fake_mod.Anthropic = lambda api_key=None: types.SimpleNamespace(api_key=api_key)
            sys.modules["anthropic"] = fake_mod


class AnthropicImageConversionTests(unittest.TestCase):
    def setUp(self):
        self._orig_env = os.environ.copy()
        os.environ["TELEGRAM_LLM_BOT_TOKEN"] = "test-telegram-token"
        os.environ["ALLOWED_USER_IDS"] = "12345"
        os.environ["AI_PROVIDER"] = "anthropic"
        os.environ["ANTHROPIC_API_KEY"] = "test-anthropic-key"
        os.environ["ANTHROPIC_MODEL"] = "claude-opus-5-5"
        _ensure_sdk_stubs()

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._orig_env)

    def test_converts_data_url_image_blocks_without_mutating_input(self):
        import config
        import ai_providers.anthropic_ai_provider as anthropic_provider

        importlib.reload(config)
        importlib.reload(anthropic_provider)

        messages = [
            {"role": "system", "content": "Be concise."},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "What is this?"},
                    {
                        "type": "image_url",
                        "image_url": {"url": "data:image/jpeg;base64,QUJDRA=="},
                    },
                ],
            },
            {"role": "assistant", "content": "It is a sample."},
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": "data:image/png;base64,WVlZWQ=="},
                    },
                ],
            },
        ]
        original_snapshot = copy.deepcopy(messages)

        captured_kwargs = []

        class _FakeMessages:
            def create(self, **kwargs):
                captured_kwargs.append(kwargs)
                return types.SimpleNamespace(
                    content=[types.SimpleNamespace(type="text", text="Looks good.")]
                )

        anthropic_provider.CLIENT = types.SimpleNamespace(messages=_FakeMessages())
        answer = anthropic_provider.ask_anthropic(messages, max_length=250)

        self.assertEqual(answer, "Looks good.")
        self.assertEqual(messages, original_snapshot)
        self.assertEqual(len(captured_kwargs), 1)
        sent_messages = captured_kwargs[0]["messages"]
        self.assertEqual(
            sent_messages[0]["content"],
            [
                {"type": "text", "text": "What is this?"},
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/jpeg",
                        "data": "QUJDRA==",
                    },
                },
            ],
        )
        self.assertEqual(
            sent_messages[2]["content"],
            [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": "WVlZWQ==",
                    },
                },
            ],
        )

    def test_normalizes_jpg_mime_and_supports_url_and_string_payloads(self):
        import config
        import ai_providers.anthropic_ai_provider as anthropic_provider

        importlib.reload(config)
        importlib.reload(anthropic_provider)

        captured_kwargs = []

        class _FakeMessages:
            def create(self, **kwargs):
                captured_kwargs.append(kwargs)
                return types.SimpleNamespace(
                    content=[types.SimpleNamespace(type="text", text="OK")]
                )

        anthropic_provider.CLIENT = types.SimpleNamespace(messages=_FakeMessages())
        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": "data:image/jpg;base64,MTIzNA==",
                    },
                    {
                        "type": "image_url",
                        "image_url": {"url": "https://example.com/pic.png"},
                    },
                    {
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": "image/webp",
                            "data": "V0VCUA==",
                        },
                    },
                ],
            }
        ]
        anthropic_provider.ask_anthropic(messages, max_length=100)
        sent_content = captured_kwargs[0]["messages"][0]["content"]
        self.assertEqual(
            sent_content,
            [
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/jpeg",
                        "data": "MTIzNA==",
                    },
                },
                {
                    "type": "image",
                    "source": {
                        "type": "url",
                        "url": "https://example.com/pic.png",
                    },
                },
                {
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/webp",
                        "data": "V0VCUA==",
                    },
                },
            ],
        )

    def test_handle_photo_message_sends_anthropic_image_block(self):
        import config
        import ai_providers.anthropic_ai_provider as anthropic_provider
        import ai_providers.rate_limited_ai_wrapper as wrapper
        import main

        importlib.reload(config)
        importlib.reload(anthropic_provider)
        importlib.reload(wrapper)
        importlib.reload(main)

        sample_image_path = REPO_ROOT / "tests" / "mock_data" / "sample_input_image.png"
        image_bytes = sample_image_path.read_bytes()

        captured_kwargs = []
        replies = []

        class _FakeMessages:
            def create(self, **kwargs):
                captured_kwargs.append(kwargs)
                return types.SimpleNamespace(
                    content=[types.SimpleNamespace(type="text", text="Saw the image.")]
                )

        anthropic_provider.CLIENT = types.SimpleNamespace(messages=_FakeMessages())

        class _FakeFile:
            file_size = len(image_bytes)

            async def download_to_memory(self, out):
                out.write(image_bytes)

        class _FakeBot:
            async def get_file(self, file_id):
                return _FakeFile()

        class _FakeMessage:
            media_group_id = None
            photo = [types.SimpleNamespace(file_id="file-1", file_size=len(image_bytes))]
            caption = "Describe this photo"

            async def reply_text(self, text):
                replies.append(text)

        fake_update = types.SimpleNamespace(
            effective_user=types.SimpleNamespace(id=12345),
            message=_FakeMessage(),
        )
        fake_context = types.SimpleNamespace(bot=_FakeBot())

        asyncio.run(main.handle_photo_message(fake_update, fake_context))

        self.assertEqual(replies, ["Saw the image."])
        self.assertEqual(len(captured_kwargs), 1)
        sent_content = captured_kwargs[0]["messages"][0]["content"]
        self.assertEqual(sent_content[0], {"type": "text", "text": "Describe this photo"})
        self.assertEqual(sent_content[1]["type"], "image")
        self.assertEqual(sent_content[1]["source"]["type"], "base64")
        self.assertEqual(sent_content[1]["source"]["media_type"], "image/jpeg")
        self.assertTrue(len(sent_content[1]["source"]["data"]) > 0)

    def test_rejects_malformed_image_url_blocks(self):
        import config
        import ai_providers.anthropic_ai_provider as anthropic_provider

        importlib.reload(config)
        importlib.reload(anthropic_provider)

        for bad_block in (
            {"type": "image_url", "image_url": {}},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg,notbase64"}},
            {"type": "image_url", "image_url": {"url": "ftp://example.com/img.png"}},
        ):
            with self.assertRaises(ValueError):
                anthropic_provider.convert_image_url_block(bad_block)


if __name__ == "__main__":
    unittest.main()
