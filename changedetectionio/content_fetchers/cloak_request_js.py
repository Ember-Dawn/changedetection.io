"""Run CloakBrowser Watch-level JavaScript after Browser Steps, not at navigation.

The pinned changedetection.io-cloak-browser 0.1.1 fetcher calls Request JS
immediately after navigation, before its page wait and Browser Steps. Reuse the
upstream run/final extraction/cleanup unchanged by putting this one extra
operation at its existing ``iterate_browser_steps`` checkpoint.

Both isolated and shared CloakBrowser fetchers use this opt-in class wrapper.
No upstream plugin files, global Playwright methods, or shared Context are patched.
"""
import asyncio
from functools import lru_cache


# A non-action step causes the upstream plugin to visit its browser-step
# checkpoint even when the Watch has no configured Browser Steps. It is kept
# instance-local and never written back to the Watch/datastore.
_CHECKPOINT = {'operation': 'Choose one', 'selector': '', 'optional_value': ''}
_REQUEST_JS_TIMEOUT_SECONDS = 20


class LateCloakRequestJS:
    async def run(self, *args, **kwargs):
        code = getattr(self, 'webdriver_js_execute_code', None)
        if not isinstance(code, str) or not code.strip():
            return await super().run(*args, **kwargs)

        original_steps = self.browser_steps
        self._late_request_js = code
        # Suppress the upstream early JS; leave it to our checkpoint override.
        self.webdriver_js_execute_code = None
        if not original_steps:
            self.browser_steps = [dict(_CHECKPOINT)]
        try:
            return await super().run(*args, **kwargs)
        finally:
            self.webdriver_js_execute_code = code
            self.browser_steps = original_steps
            self._late_request_js = None

    async def iterate_browser_steps(self, start_url=None):
        # Retain configured interaction steps, screenshots and upstream errors.
        if self.browser_steps and self.browser_steps != [_CHECKPOINT]:
            await super().iterate_browser_steps(start_url=start_url)

        code = getattr(self, '_late_request_js', None)
        if not code:
            return
        # Do not silently treat a failed extraction script as a valid snapshot.
        self._late_request_js = None
        try:
            await asyncio.wait_for(
                self.page.evaluate(code), timeout=_REQUEST_JS_TIMEOUT_SECONDS
            )
        except Exception as exc:
            from changedetectionio.content_fetchers.exceptions import PageUnloadable
            raise PageUnloadable(
                url=start_url or '',
                status_code=getattr(self, 'status_code', None),
                message=f'CloakBrowser Request JavaScript failed: {exc}',
            ) from exc


@lru_cache(maxsize=4)
def with_late_request_js(fetcher_class):
    """Cache the subclass so both plugin backends retain their original identity/capabilities."""
    return type(
        f'{fetcher_class.__name__}WithLateRequestJS',
        (LateCloakRequestJS, fetcher_class),
        {'__module__': __name__},
    )
