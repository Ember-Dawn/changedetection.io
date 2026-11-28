"""Dependency-free regression checks for CloakBrowser Request JS ordering."""
import asyncio
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load_mixin():
    spec = importlib.util.spec_from_file_location(
        'cloak_request_js_test_module',
        ROOT / 'changedetectionio/content_fetchers/cloak_request_js.py',
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakePage:
    def __init__(self, events):
        self.events = events

    async def evaluate(self, code):
        self.events.append('js:' + code)


class FakeUpstreamFetcher:
    def __init__(self, steps=None, code=None):
        self.browser_steps = steps
        self.webdriver_js_execute_code = code
        self.page = None
        self.events = []

    async def iterate_browser_steps(self, start_url=None):
        for step in self.browser_steps or []:
            if step['operation'] != 'Choose one':
                self.events.append('step:' + step['operation'])

    async def run(self):
        self.page = FakePage(self.events)
        self.events.append('navigate')
        if self.webdriver_js_execute_code:
            self.events.append('early-js')
        self.events.append('wait')
        if self.browser_steps:
            await self.iterate_browser_steps(start_url='https://example.test/')
            self.events.append('final-wait')
        self.events.append('extract')
        return 'snapshot'


def test_both_cloak_backends_use_late_checkpoint_without_early_js():
    module = load_mixin()
    for steps in (None, [{'operation': 'Click element', 'selector': 'a', 'optional_value': ''}]):
        cls = module.with_late_request_js(FakeUpstreamFetcher)
        obj = cls(steps=steps, code='document.body.dataset.flag = "ok"')
        assert asyncio.run(obj.run()) == 'snapshot'
        assert 'early-js' not in obj.events
        assert obj.events.index('wait') < obj.events.index('js:document.body.dataset.flag = "ok"')
        assert obj.events.index('js:document.body.dataset.flag = "ok"') < obj.events.index('extract')
        if steps:
            assert obj.events.index('step:Click element') < obj.events.index('js:document.body.dataset.flag = "ok"')
        assert obj.browser_steps is steps
        assert obj.webdriver_js_execute_code == 'document.body.dataset.flag = "ok"'


def test_non_cloak_or_empty_js_keeps_original_behavior():
    module = load_mixin()
    cls = module.with_late_request_js(FakeUpstreamFetcher)
    obj = cls(code='   ')
    asyncio.run(obj.run())
    assert obj.events == ['navigate', 'early-js', 'wait', 'extract']


def test_single_form_field_and_browser_specific_visibility():
    html = (ROOT / 'changedetectionio/blueprint/ui/templates/edit.html').read_text()
    assert html.count('render_field(form.webdriver_js_execute_code)') == 1
    assert ('fetch_backend=html_webdriver fetch_backend=html_cloakbrowser '
            'fetch_backend=html_cloakbrowser_shared') in html
    source = (ROOT / 'changedetectionio/content_fetchers/__init__.py').read_text()
    assert "prefer_fetch_backend in ('html_cloakbrowser', 'html_cloakbrowser_shared')" in source


def test_js_exception_blocks_snapshot_and_restores_watch_fields():
    import sys
    from types import ModuleType

    module = load_mixin()
    error_module = ModuleType('changedetectionio.content_fetchers.exceptions')

    class FakePageUnloadable(Exception):
        def __init__(self, **kwargs):
            super().__init__(kwargs['message'])
            self.details = kwargs

    error_module.PageUnloadable = FakePageUnloadable
    previous = sys.modules.get(error_module.__name__)
    sys.modules[error_module.__name__] = error_module

    class BrokenPage:
        async def evaluate(self, code):
            raise RuntimeError('selector missing')

    class BrokenUpstream(FakeUpstreamFetcher):
        async def run(self):
            self.page = BrokenPage()
            self.events.append('navigate')
            if self.webdriver_js_execute_code:
                self.events.append('early-js')
            self.events.append('wait')
            if self.browser_steps:
                await self.iterate_browser_steps(start_url='https://example.test/')
            self.events.append('extract')
            return 'snapshot'

    obj = module.with_late_request_js(BrokenUpstream)(code='bad_script()')
    try:
        try:
            asyncio.run(obj.run())
            assert False, 'The failed script must prevent snapshot extraction'
        except FakePageUnloadable as exc:
            assert 'selector missing' in str(exc)
            assert exc.details['url'] == 'https://example.test/'
        assert obj.events == ['navigate', 'wait']
        assert obj.browser_steps is None
        assert obj.webdriver_js_execute_code == 'bad_script()'
    finally:
        if previous is None:
            del sys.modules[error_module.__name__]
        else:
            sys.modules[error_module.__name__] = previous
