"""Exercise coordinator and sensors against a fake HA surface and HTTP server."""
import importlib.util
from datetime import datetime, timezone
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).parents[1] / 'custom_components/kozmufigyelo'
BOX = '<div class="box"><div class="name-date"><a href="https://dpmv.hu/hirek/test" class="title">Szigethalom</a><small>2026-12-09 11:00</small></div><p>Előnézet</p></div>'

class FakeResponse:
    def __init__(self, status):
        self.status = status
        self.content = self
    async def __aenter__(self): return self
    async def __aexit__(self, *args): return False
    async def iter_chunked(self, size): yield BOX.encode()

class FakeSession:
    def __init__(self): self.status = {1: 200, 2: 200, 3: 200}
    def get(self, url, params, allow_redirects): return FakeResponse(self.status[params['oldal']])

class FakeCoordinator:
    def __init__(self, hass, logger, name, update_method, update_interval):
        self.data = None
        self.update_method = update_method
        self.last_update_success = True
    async def async_config_entry_first_refresh(self): await self.refresh()
    async def refresh(self):
        try:
            self.data = await self.update_method()
            self.last_update_success = True
        except UpdateFailed:
            self.last_update_success = False
            raise

class UpdateFailed(Exception): pass
class CoordinatorEntity:
    def __init__(self, coordinator): self.coordinator = coordinator
    @property
    def available(self): return self.coordinator.last_update_success
class SensorEntity: pass
class SensorDeviceClass: TIMESTAMP = 'timestamp'

class IntegrationTests(unittest.IsolatedAsyncioTestCase):
    async def test_complete_partial_failure_and_recovery(self):
        names = ['aiohttp', 'homeassistant', 'homeassistant.config_entries', 'homeassistant.core', 'homeassistant.helpers', 'homeassistant.helpers.aiohttp_client', 'homeassistant.helpers.update_coordinator', 'homeassistant.util', 'homeassistant.util.dt', 'homeassistant.components', 'homeassistant.components.sensor']
        modules = {n: ModuleType(n) for n in names}
        modules['aiohttp'].ClientError = type('ClientError', (Exception,), {})
        modules['homeassistant.config_entries'].ConfigEntry = type('ConfigEntry', (), {})
        modules['homeassistant.core'].HomeAssistant = type('HomeAssistant', (), {})
        session = FakeSession()
        modules['homeassistant.helpers.aiohttp_client'].async_get_clientsession = lambda _: session
        modules['homeassistant.helpers.update_coordinator'].DataUpdateCoordinator = FakeCoordinator
        modules['homeassistant.helpers.update_coordinator'].CoordinatorEntity = CoordinatorEntity
        modules['homeassistant.helpers.update_coordinator'].UpdateFailed = UpdateFailed
        modules['homeassistant.util'].dt = modules['homeassistant.util.dt']
        modules['homeassistant.util.dt'].utcnow = lambda: datetime.now(timezone.utc)
        modules['homeassistant.components.sensor'].SensorEntity = SensorEntity
        modules['homeassistant.components.sensor'].SensorDeviceClass = SensorDeviceClass
        with patch.dict(sys.modules, modules):
            spec = importlib.util.spec_from_file_location('health_test_component', ROOT / '__init__.py', submodule_search_locations=[str(ROOT)])
            package = importlib.util.module_from_spec(spec)
            with patch.dict(sys.modules, {'health_test_component': package}):
                spec.loader.exec_module(package)
                sensor_spec = importlib.util.spec_from_file_location('health_test_component.sensor', ROOT / 'sensor.py')
                sensor_module = importlib.util.module_from_spec(sensor_spec)
                sensor_spec.loader.exec_module(sensor_module)
                class Hass:
                    data = {}
                    config_entries = SimpleNamespace(async_forward_entry_setups=self.forward)
                    async def async_add_executor_job(self, fn, *args): return fn(*args)
                hass = Hass()
                entry = SimpleNamespace(data={'town': 'Szigethalom', 'pages': 3}, entry_id='test')
                await package.async_setup_entry(hass, entry)
                coordinator = hass.data['kozmufigyelo']['test']
                checked = sensor_module.NoticeSensor(coordinator, entry, 'checked')
                count = sensor_module.NoticeSensor(coordinator, entry, 'count')
                first_success = checked.native_value
                self.assertIsNotNone(first_success)
                self.assertTrue(count.extra_state_attributes['complete'])
                session.status[2] = 503
                await coordinator.refresh()
                self.assertEqual(checked.native_value, first_success)
                self.assertEqual(count.native_value, 1)
                self.assertFalse(count.extra_state_attributes['complete'])
                self.assertEqual(count.extra_state_attributes['failed_pages'], [2])
                session.status[1] = 503
                with self.assertRaises(UpdateFailed): await coordinator.refresh()
                self.assertTrue(checked.available)
                self.assertFalse(count.available)
                self.assertEqual(checked.native_value, first_success)
                self.assertFalse(checked.extra_state_attributes['source_available'])
                session.status = {1: 200, 2: 200, 3: 200}
                await coordinator.refresh()
                self.assertTrue(count.available)
                self.assertTrue(count.extra_state_attributes['complete'])
    async def forward(self, *args): pass
