import importlib
import os
import sys
import types
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _load_dotenv_into_environ(env_path: Path) -> None:
    """Load key=value pairs from .env into os.environ without overwriting existing vars or printing values."""
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


def _ensure_real_anthropic_sdk():
    """Return the real anthropic module, clearing any test stub if present."""
    mod = sys.modules.get("anthropic")
    if mod is not None and getattr(mod, "__file__", None) is None:
        del sys.modules["anthropic"]
    try:
        return importlib.import_module("anthropic")
    except ModuleNotFoundError:
        return None


class AnthropicLiveTests(unittest.TestCase):
    def setUp(self):
        self._orig_env = os.environ.copy()
        _load_dotenv_into_environ(REPO_ROOT / ".env")
        if not os.environ.get("ANTHROPIC_API_KEY") and os.environ.get("ANTHROPIC_LINKED_KEY"):
            os.environ["ANTHROPIC_API_KEY"] = os.environ["ANTHROPIC_LINKED_KEY"]
        if not os.environ.get("ANTHROPIC_MODEL"):
            os.environ["ANTHROPIC_MODEL"] = "claude-opus-5-5"
        os.environ.setdefault("AI_PROVIDER", "anthropic")

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._orig_env)

    def test_live_anthropic_returns_textual_answer(self):
        real_anthropic = _ensure_real_anthropic_sdk()
        if real_anthropic is None:
            self.skipTest("anthropic package is not installed in the active Python environment")
        if not os.environ.get("ANTHROPIC_API_KEY"):
            self.skipTest("ANTHROPIC_API_KEY / ANTHROPIC_LINKED_KEY not set (add .env to run live test)")

        import config
        import ai_providers.anthropic_ai_provider as anthropic_provider
        import ai_providers.rate_limited_ai_wrapper as wrapper

        importlib.reload(config)
        importlib.reload(anthropic_provider)
        importlib.reload(wrapper)

        messages = [
            {"role": "system", "content": "Reply briefly in one sentence."},
            {"role": "user", "content": "hi! Up and running?"},
        ]
        answer = wrapper.ask_gpt_multi_message(
            messages,
            max_length=500,
            user_defined_provider="anthropic",
        )
        self.assertIsInstance(answer, str)
        self.assertTrue(len(answer.strip()) > 0)
        self.assertNotEqual(answer, "<non textual answer, not supported yet>")
        self.assertFalse(answer.startswith("Error while sending to AI provider:"), msg=answer)

    def test_live_anthropic_handles_sample_image(self):
        real_anthropic = _ensure_real_anthropic_sdk()
        if real_anthropic is None:
            self.skipTest("anthropic package is not installed in the active Python environment")
        if not os.environ.get("ANTHROPIC_API_KEY"):
            self.skipTest("ANTHROPIC_API_KEY / ANTHROPIC_LINKED_KEY not set (add .env to run live test)")

        from PIL import Image
        import config
        import ai_providers.anthropic_ai_provider as anthropic_provider
        import ai_providers.rate_limited_ai_wrapper as wrapper
        from utils.images import encode_image_to_data_url, openai_requirements_image_resize

        importlib.reload(config)
        importlib.reload(anthropic_provider)
        importlib.reload(wrapper)

        sample_image_path = REPO_ROOT / "tests" / "mock_data" / "sample_input_image.png"
        self.assertTrue(sample_image_path.is_file(), f"Missing sample image: {sample_image_path}")

        with Image.open(sample_image_path) as img:
            img_resized = openai_requirements_image_resize(img)
            data_url = encode_image_to_data_url(img_resized, fmt="JPEG")

        messages = [
            {"role": "system", "content": "Reply briefly in one sentence."},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Briefly describe what you see in this image."},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            },
        ]
        answer = wrapper.ask_gpt_multi_message(
            messages,
            max_length=500,
            user_defined_provider="anthropic",
        )
        self.assertIsInstance(answer, str)
        self.assertTrue(len(answer.strip()) > 0)
        self.assertNotEqual(answer, "<non textual answer, not supported yet>")
        self.assertFalse(answer.startswith("Error while sending to AI provider:"), msg=answer)


class AnthropicResponseParsingTests(unittest.TestCase):
    def setUp(self):
        self._orig_env = os.environ.copy()
        os.environ["AI_PROVIDER"] = "anthropic"
        os.environ["ANTHROPIC_API_KEY"] = "test-key"
        os.environ["ANTHROPIC_MODEL"] = "claude-opus-5-5"
        if "anthropic" not in sys.modules:
            try:
                import anthropic  # noqa: F401
            except ModuleNotFoundError:
                fake_mod = types.ModuleType("anthropic")
                fake_mod.Anthropic = lambda api_key=None: types.SimpleNamespace(api_key=api_key)
                sys.modules["anthropic"] = fake_mod

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._orig_env)

    def test_extracts_text_after_thinking_block(self):
        import config
        import ai_providers.anthropic_ai_provider as anthropic_provider

        importlib.reload(config)
        importlib.reload(anthropic_provider)

        thinking_block = types.SimpleNamespace(type="thinking", thinking="Let me think...")
        text_block = types.SimpleNamespace(type="text", text="Yes, up and running!")
        fake_response = types.SimpleNamespace(content=[thinking_block, text_block])

        anthropic_provider.CLIENT = types.SimpleNamespace(
            messages=types.SimpleNamespace(create=lambda **kwargs: fake_response)
        )
        answer = anthropic_provider.ask_anthropic(
            [{"role": "user", "content": "hi! Up and running?"}],
            max_length=500,
        )
        self.assertEqual(answer, "Yes, up and running!")

    def test_joins_multiple_text_blocks_and_handles_empty(self):
        import config
        import ai_providers.anthropic_ai_provider as anthropic_provider

        importlib.reload(config)
        importlib.reload(anthropic_provider)

        blocks = [
            types.SimpleNamespace(type="text", text="Part one."),
            types.SimpleNamespace(type="tool_use", name="unused", input={}),
            types.SimpleNamespace(type="text", text="Part two."),
        ]
        self.assertEqual(
            anthropic_provider.extract_text_from_content(blocks),
            "Part one.\nPart two.",
        )
        self.assertEqual(
            anthropic_provider.extract_text_from_content(
                [types.SimpleNamespace(type="thinking", thinking="only thinking")]
            ),
            "<non textual answer, not supported yet>",
        )


if __name__ == "__main__":
    unittest.main()
