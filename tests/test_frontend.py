"""Verify optional frontend registration using HA API stubs."""

import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

ROOT = Path(__file__).parents[1] / "custom_components/eldom"


class FrontendTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        modules = {}
        for name in ("homeassistant", "homeassistant.components",
                     "homeassistant.components.http", "homeassistant.components.frontend"):
            modules[name] = ModuleType(name)
            modules[name].__path__ = []
        modules["homeassistant.components.http"].StaticPathConfig = (
            lambda url, path, cache: SimpleNamespace(url_path=url, path=path, cache_headers=cache)
        )
        self.add = MagicMock()
        modules["homeassistant.components.frontend"].add_extra_js_url = self.add
        context = patch.dict(sys.modules, modules)
        context.start()
        self.addCleanup(context.stop)
        spec = importlib.util.spec_from_file_location("eldom_frontend_test", ROOT / "frontend.py")
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        self.hass = SimpleNamespace(
            data={}, config=SimpleNamespace(components={"http", "frontend"}),
            http=SimpleNamespace(async_register_static_paths=AsyncMock()),
        )

    async def test_registers_only_the_public_js_and_loads_it_once(self):
        await self.module.async_register_frontend(self.hass)
        await self.module.async_register_frontend(self.hass)
        self.hass.http.async_register_static_paths.assert_awaited_once()
        paths = self.hass.http.async_register_static_paths.call_args.args[0]
        self.assertEqual(len(paths), 1)
        self.assertEqual(paths[0].url_path, self.module.CARD_PATH)
        self.assertTrue(Path(paths[0].path).is_file())
        self.assertEqual(Path(paths[0].path).suffix, ".js")
        self.assertFalse(paths[0].cache_headers)
        self.add.assert_called_once_with(self.hass, self.module.CARD_URL)

    async def test_headless_setup_does_not_access_frontend_state(self):
        self.hass.config.components = {"http"}
        await self.module.async_register_frontend(self.hass)
        self.add.assert_not_called()

    async def test_failed_registration_can_be_retried(self):
        self.hass.http.async_register_static_paths.side_effect = RuntimeError("test")
        with self.assertRaises(RuntimeError):
            await self.module.async_register_frontend(self.hass)
        self.assertNotIn(self.module.REGISTERED, self.hass.data)
        self.hass.http.async_register_static_paths.side_effect = None
        await self.module.async_register_frontend(self.hass)
        self.assertTrue(self.hass.data[self.module.REGISTERED])
