"""Tests for the Playwright-free Native Browser mode in LiveBrowserController."""
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[2]


def _load_live_browser_module(fake_gate, fake_manager, fake_manual, fake_geometry):
    pkg = types.ModuleType('changedetection_cloak_shared')
    pkg.__path__ = [str(ROOT / 'integrations/cloakbrowser-shared/changedetection_cloak_shared')]
    cd_pkg = types.ModuleType('changedetectionio')
    cd_pkg.live_browser_gate = fake_gate

    mgr_mod = types.ModuleType('changedetection_cloak_shared.manager')
    mgr_mod.manager = fake_manager
    manual_mod = types.ModuleType('changedetection_cloak_shared.manual_session')
    manual_mod.manual_sessions = fake_manual
    geom_mod = types.ModuleType('changedetection_cloak_shared.headed_geometry')
    geom_mod.WIDTH = fake_geometry.WIDTH
    geom_mod.HEIGHT = fake_geometry.HEIGHT
    geom_mod._fit_once = fake_geometry._fit_once

    stubs = {
        'changedetectionio': cd_pkg,
        'changedetectionio.live_browser_gate': fake_gate,
        'changedetection_cloak_shared': pkg,
        'changedetection_cloak_shared.manager': mgr_mod,
        'changedetection_cloak_shared.manual_session': manual_mod,
        'changedetection_cloak_shared.headed_geometry': geom_mod,
    }
    spec = importlib.util.spec_from_file_location(
        'changedetection_cloak_shared.live_browser',
        ROOT / 'integrations/cloakbrowser-shared/changedetection_cloak_shared/live_browser.py',
    )
    mod = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, stubs):
        spec.loader.exec_module(mod)
    return mod, stubs


class NativeBrowserControllerTests(unittest.TestCase):
    def _make_controller(self):
        fake_gate = types.SimpleNamespace(
            pause=MagicMock(),
            drain=MagicMock(return_value=True),
            resume=MagicMock(),
        )
        fake_manager = types.SimpleNamespace(
            status=MagicMock(return_value={
                'active_jobs': 0,
                'preview_operations': 0,
                'active_pages': 0,
                'mode': 'headless',
                'context_alive': False,
            }),
            switch_live_mode=MagicMock(),
            suspend_for_external_browser=MagicMock(),
            resume_from_external_browser=MagicMock(),
        )
        fake_manual = types.SimpleNamespace(
            inspect=MagicMock(return_value={'active': False, 'opening': False})
        )
        fake_geometry = types.SimpleNamespace(
            WIDTH=1366,
            HEIGHT=900,
            _fit_once=MagicMock(return_value=((0, 0, 1366, 900), (0, 0, 1366, 900), True)),
        )
        return fake_gate, fake_manager, fake_manual, fake_geometry

    def test_native_mode_start_and_stop_lifecycle(self):
        fake_gate, fake_manager, fake_manual, fake_geometry = self._make_controller()
        lb_mod, stubs = _load_live_browser_module(fake_gate, fake_manager, fake_manual, fake_geometry)
        fake_proc = MagicMock()
        fake_proc.poll.return_value = None

        ctrl = lb_mod.LiveBrowserController()
        with patch.dict(sys.modules, stubs), \
             patch.object(ctrl, '_start_desktop'), \
             patch.object(ctrl, '_stop_desktop'), \
             patch.object(ctrl, '_resolve_native_browser', return_value='/usr/bin/chromium'), \
             patch('subprocess.Popen', return_value=fake_proc) as popen_mock:
            status = ctrl.start('owner-1', mode='native')
            self.assertEqual(status['phase'], 'active')
            self.assertEqual(status['mode'], 'native')
            self.assertTrue(status['owned'])
            self.assertFalse(status['native_exited'])
            fake_manager.suspend_for_external_browser.assert_called_once()
            fake_manager.switch_live_mode.assert_not_called()
            cmd = popen_mock.call_args.args[0]
            self.assertEqual(cmd[0], '/usr/bin/chromium')
            self.assertFalse(any('--remote-debugging-port' in arg for arg in cmd))

            stop_status = ctrl.stop('owner-1')
            self.assertEqual(stop_status['phase'], 'idle')
            self.assertIsNone(stop_status['mode'])
            fake_proc.terminate.assert_called_once()
            fake_manager.resume_from_external_browser.assert_called_once()
            fake_gate.resume.assert_called_once()

    def test_rejects_unknown_mode(self):
        fake_gate, fake_manager, fake_manual, fake_geometry = self._make_controller()
        lb_mod, _ = _load_live_browser_module(fake_gate, fake_manager, fake_manual, fake_geometry)
        ctrl = lb_mod.LiveBrowserController()
        with self.assertRaises(lb_mod.LiveBrowserError):
            ctrl.start('owner-1', mode='bogus')

    def test_third_tab_markup_and_script_present(self):
        base = ROOT / 'changedetectionio/blueprint/manual_browser'
        html = (base / 'templates/manual-browser.html').read_text(encoding='utf-8')
        js = (base / 'static/manual-live.js').read_text(encoding='utf-8')
        self.assertEqual(html.count('id="manual-mode-native"'), 1)
        self.assertIn("selectedMode === 'native'", js)
        self.assertIn("mode: startMode", js)


if __name__ == '__main__':
    unittest.main()
