import importlib
import os
import sys
import types
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _ensure_optional_sdk_stubs():
    """Provide minimal module stubs only when third-party SDKs are absent in the test runner."""
    if "openai" not in sys.modules:
        try:
            import openai  # noqa: F401
        except ModuleNotFoundError:
            openai_mod = types.ModuleType("openai")

            class _FakeOpenAI:
                def __init__(self, api_key=None):
                    self.api_key = api_key

            openai_mod.OpenAI = _FakeOpenAI
            sys.modules["openai"] = openai_mod

    if "anthropic" not in sys.modules:
        try:
            import anthropic  # noqa: F401
        except ModuleNotFoundError:
            anthropic_mod = types.ModuleType("anthropic")

            class _FakeAnthropic:
                def __init__(self, api_key=None):
                    self.api_key = api_key

            anthropic_mod.Anthropic = _FakeAnthropic
            sys.modules["anthropic"] = anthropic_mod

    if "PIL" not in sys.modules:
        try:
            from PIL import Image  # noqa: F401
        except ModuleNotFoundError:
            pil_mod = types.ModuleType("PIL")
            pil_image_mod = types.ModuleType("PIL.Image")
            pil_image_mod.Image = object
            pil_mod.Image = pil_image_mod
            sys.modules["PIL"] = pil_mod
            sys.modules["PIL.Image"] = pil_image_mod

    if "telegram" not in sys.modules:
        try:
            import telegram  # noqa: F401
        except ModuleNotFoundError:
            tg_mod = types.ModuleType("telegram")
            tg_mod.Update = object
            tg_mod.InlineKeyboardButton = object
            tg_mod.InlineKeyboardMarkup = object

            tg_ext_mod = types.ModuleType("telegram.ext")
            tg_ext_mod.Application = object
            tg_ext_mod.CommandHandler = object
            tg_ext_mod.ContextTypes = types.SimpleNamespace(DEFAULT_TYPE=object)
            tg_ext_mod.MessageHandler = object
            tg_ext_mod.CallbackQueryHandler = object
            tg_ext_mod.filters = types.SimpleNamespace(
                User=lambda *a, **kw: None,
                PHOTO=None,
                Document=types.SimpleNamespace(ALL=None),
                TEXT=None,
                COMMAND=None,
            )
            sys.modules["telegram"] = tg_mod
            sys.modules["telegram.ext"] = tg_ext_mod


class EnabledProvidersTests(unittest.TestCase):
    def setUp(self):
        self._orig_env = os.environ.copy()
        os.environ["TELEGRAM_LLM_BOT_TOKEN"] = "test-telegram-token"
        os.environ["ALLOWED_USER_IDS"] = "12345"
        os.environ["AI_PROVIDER"] = "anthropic"
        os.environ["ANTHROPIC_API_KEY"] = "test-anthropic-key"
        os.environ["ANTHROPIC_MODEL"] = "claude-3-5-sonnet-latest"
        os.environ.pop("OPENAI_API_KEY", None)
        os.environ.pop("OPENAI_MODEL", None)
        _ensure_optional_sdk_stubs()

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._orig_env)

    def test_config_lists_only_anthropic_by_default(self):
        import config

        importlib.reload(config)
        self.assertEqual(config.ENABLED_PROVIDERS, ["anthropic"])
        self.assertTrue(config.is_provider_enabled("anthropic"))
        self.assertTrue(config.is_provider_enabled("ANTHROPIC"))
        self.assertFalse(config.is_provider_enabled("openai"))
        self.assertEqual(
            config.filter_enabled_provider_indicators(
                {
                    "openai": ["o:", "о:"],
                    "anthropic": ["a:", "а:", "c:", "с:"],
                }
            ),
            {"anthropic": ["a:", "а:", "c:", "с:"]},
        )

    def test_openai_provider_skips_init_when_disabled(self):
        import config
        import ai_providers.open_ai_provider as open_ai_provider

        importlib.reload(config)
        importlib.reload(open_ai_provider)
        self.assertIsNone(open_ai_provider.MODEL)
        self.assertIsNone(open_ai_provider.CLIENT)

    def test_anthropic_provider_skips_init_when_disabled(self):
        import config
        import ai_providers.anthropic_ai_provider as anthropic_provider

        os.environ.pop("ANTHROPIC_API_KEY", None)
        os.environ.pop("ANTHROPIC_MODEL", None)
        os.environ["AI_PROVIDER"] = "openai"
        os.environ["OPENAI_API_KEY"] = "test-openai-key"
        importlib.reload(config)
        orig_providers = config.ENABLED_PROVIDERS[:]
        try:
            config.ENABLED_PROVIDERS[:] = ["openai"]
            importlib.reload(anthropic_provider)
            self.assertIsNone(anthropic_provider.MODEL)
            self.assertIsNone(anthropic_provider.CLIENT)
        finally:
            config.ENABLED_PROVIDERS[:] = orig_providers

    def test_anthropic_provider_initializes_when_enabled_even_if_env_unset(self):
        import config
        import ai_providers.anthropic_ai_provider as anthropic_provider

        os.environ.pop("AI_PROVIDER", None)
        importlib.reload(config)
        importlib.reload(anthropic_provider)
        self.assertEqual(anthropic_provider.MODEL, "claude-3-5-sonnet-latest")
        self.assertIsNotNone(anthropic_provider.CLIENT)

    def test_ask_anthropic_omits_system_when_missing(self):
        import config
        import ai_providers.anthropic_ai_provider as anthropic_provider

        importlib.reload(config)
        importlib.reload(anthropic_provider)

        captured_calls = []

        class _FakeMessages:
            def create(self, **kwargs):
                captured_calls.append(kwargs)
                return types.SimpleNamespace(
                    content=[types.SimpleNamespace(text="ok")]
                )

        anthropic_provider.CLIENT = types.SimpleNamespace(messages=_FakeMessages())
        res_no_sys = anthropic_provider.ask_anthropic(
            [{"role": "user", "content": "hello"}],
            max_length=123,
        )
        self.assertEqual(res_no_sys, "ok")
        self.assertNotIn("system", captured_calls[0])

        res_with_sys = anthropic_provider.ask_anthropic(
            [
                {"role": "system", "content": "Be brief."},
                {"role": "user", "content": "hello"},
            ],
            max_length=123,
        )
        self.assertEqual(res_with_sys, "ok")
        self.assertEqual(captured_calls[1]["system"], "Be brief.")

    def test_wrapper_blocks_disabled_provider_and_validates_env(self):
        import config
        import ai_providers.rate_limited_ai_wrapper as wrapper

        importlib.reload(config)
        importlib.reload(wrapper)

        self.assertEqual(wrapper.PROVIDER_FROM_ENV, "anthropic")
        result = wrapper.ask_gpt_multi_message(
            [{"role": "user", "content": "hi"}],
            max_length=100,
            user_defined_provider="openai",
        )
        self.assertIn("disabled", result.lower())

        os.environ["AI_PROVIDER"] = "openai"
        with self.assertRaises(ValueError):
            wrapper.resolve_default_provider()

        os.environ.pop("AI_PROVIDER", None)
        self.assertEqual(wrapper.resolve_default_provider(), "anthropic")

        orig_providers = config.ENABLED_PROVIDERS[:]
        try:
            config.ENABLED_PROVIDERS[:] = []
            with self.assertRaises(ValueError):
                wrapper.resolve_default_provider()
        finally:
            config.ENABLED_PROVIDERS[:] = orig_providers

    def test_main_disables_openai_prefix_switching_and_stripping(self):
        import config
        import ai_providers.rate_limited_ai_wrapper as wrapper
        import main

        importlib.reload(config)
        importlib.reload(wrapper)
        importlib.reload(main)

        self.assertNotIn("openai", main.PROVIDER_INDICATORS)
        self.assertIn("anthropic", main.PROVIDER_INDICATORS)

        main.SELECTED_PROVIDER = None
        switch7, report = main.update_provider_from_user_input("o: tell me a joke")
        self.assertFalse(switch7)
        self.assertEqual(report, "")
        self.assertIsNone(main.SELECTED_PROVIDER)

        switch7_cyr, report_cyr = main.update_provider_from_user_input("о: tell me a joke")
        self.assertFalse(switch7_cyr)
        self.assertEqual(report_cyr, "")
        self.assertIsNone(main.SELECTED_PROVIDER)

        self.assertEqual(main.strip_provider_prefix("o: tell me a joke"), "o: tell me a joke")
        self.assertEqual(main.strip_provider_prefix("a: tell me a joke"), "tell me a joke")

        switch7_anthropic, report_anthropic = main.update_provider_from_user_input("a: hi")
        self.assertTrue(switch7_anthropic)
        self.assertEqual(report_anthropic, "anthropic -> anthropic")
        self.assertEqual(main.SELECTED_PROVIDER, "anthropic")


if __name__ == "__main__":
    unittest.main()
