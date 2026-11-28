"""Regression contracts for the CloakBrowser Shared Browser Steps edit UI.

These checks run without a browser or application imports. Live browser session
startup, screenshot, JavaScript execution, and lease cleanup still require Docker.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_browser_steps_asset_uses_fetcher_capability():
    template = (ROOT / 'changedetectionio/blueprint/ui/templates/edit.html').read_text()
    asset = '''<script src="{{url_for('static_content', group='js', filename='browser-steps.js')}}" defer></script>'''
    assert "{% if capabilities.supports_browser_steps %}\n" + asset in template
    assert "{% if playwright_enabled %}\n" + asset not in template


def test_browser_steps_frontend_handles_preimage_reset_and_failures():
    js = (ROOT / 'changedetectionio/static/js/browser-steps.js').read_text()
    assert 'if (ctx && c) ctx.clearRect(' in js
    assert "if (starting) return;" in js
    assert 'show_browsersteps_error(' in js
    assert 'Browser Steps session start failed' in js
    assert 'Browser Steps action failed' in js


def test_failed_session_connect_releases_resources():
    backend = (ROOT / 'changedetectionio/blueprint/browser_steps/__init__.py').read_text()
    assert "await _close_session_resources(browsersteps_start_session, label=' after failed start')" in backend
