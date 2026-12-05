# CloakBrowser integration: current status and documentation

This fork packages changedetection.io and CloakBrowser **in one Docker service**. Its optional local backend, `html_cloakbrowser_shared`, reuses **one persistent Chromium BrowserContext** and opens short-lived Pages/Tabs for monitoring tasks. A protected human-control UI can operate an additional Page using the same on-disk Profile. The upstream independent CloakBrowser backend, `html_cloakbrowser`, is retained separately.

**Documentation policy:** This README and the linked topic documents describe the *current intended implementation*. Files under [`history/`](history/) document earlier patches and may describe behavior that has since changed. When there is disagreement, inspect the current source.

## Documentation

| Read | For |
| --- | --- |
| [STATUS.md](STATUS.md) | Current implementation progress, validation and open work |
| [ARCHITECTURE.md](ARCHITECTURE.md) | BrowserManager architecture, event loop, Page/Tab concurrency and lifecycle |
| [MANUAL_BROWSER.md](MANUAL_BROWSER.md) | Login protection, interactive browser, recovery and session ownership |
| [QUICK_VERIFY.md](QUICK_VERIFY.md) | Mobile/desktop two-row verification controls, touch gestures, test mode and session safety |
| [../watch-health/ARCHITECTURE.md](../watch-health/ARCHITECTURE.md) | Fetch reliability, unified Health errors, incident recovery and delivery acknowledgement |
| [VERIFICATION.md](VERIFICATION.md) | Google/Cloudflare challenges, watch states, Apprise/Telegram and limitations |
| [OPERATIONS.md](OPERATIONS.md) | Docker deployment, troubleshooting, safe Profile backup/restore and test checklist |
| [UPSTREAM.md](UPSTREAM.md) | Exact dependency pins, upstream coupling, modification boundaries |
| [CHANGELOG.md](CHANGELOG.md) | Historical sequence of implementation milestones |
| [history/](history/) | Archived round/incident documents; reference only |

The repository root [`AGENTS.md`](../../AGENTS.md) is the recommended starting point for a future AI maintainer.

## Current at a glance

- `docker-compose.yml` builds `Dockerfile.cloakbrowser`; host HTTP port defaults to `9901` on all host network interfaces (`0.0.0.0:9901`), mapped to container port `5000`. Restrict network access using a host firewall and require application authentication; do not assume Docker-published ports are private.
- Python package versions are **pinned** (`cloakbrowser==0.7.4`, `changedetection.io-cloak-browser==0.1.1`). The CloakBrowser-managed Chromium binary is version-resolved/downloaded separately; check the running version using `python -m cloakbrowser info`.
- Shared context Profile is bind-mounted at `./browser-profile:/browser-profile`. Binary/cache data is separate: `./cloakbrowser-home:/root/.cloakbrowser`. Watch settings and history are under `./datastore:/datastore`.
- `FETCH_WORKERS=3` and default `CLOAKBROWSER_MAX_PAGES=3`. Each concurrent shared fetch leases **its own** Page, up to the available Page limit; queued checks wait. Pages close after checks, while the Profile/Context survives. A manual browser Page also consumes one permit.
- **Browsers** now offers two mutually exclusive tabs: **截图操控** (Headless Playwright Page, authenticated Socket.IO JPEG/input and HTTP fallback, with experimental CDP Screencast), and **实时浏览器** (a Headed Chromium desktop on Xvfb via authenticated noVNC). Live mode temporarily pauses Watch admission and switches the **same** persistent Profile from Headless to Headed, then restores Headless; it is not a second Profile or simultaneous browser.
- Add Watch uses the normal browser-step screenshot flow without the previously added 2-second settling / 15-second challenge waits. Known challenge screenshots can be shown without saving them as normal baselines.
- Shared scheduled watches attempt to detect known Google/Cloudflare verification pages **before** normal extraction, keep the last good content, and can notify via configured Apprise channels on first detection and later recovery. Detection and successful Telegram delivery are not guaranteed.
- Ordinary network and product-rule operational faults use Watch Health, not the older standalone product-rule alert notifier. Confirmed fault/recovery notices use Chinese Telegram HTML where all destinations are Telegram. Quick Verify is a separate authenticated mobile/desktop UI for human verification; see the dedicated docs.
- Bulk Watch actions intentionally use the classic original modal and Socket.IO handler after rollback; see OPERATIONS for Clear History caveats. This documentation/style cleanup does not change that path.
- The current file-backed datastore moves WebUI-deleted Watches into `{datastore}/.trash/`; trashed Watches stay out of active scheduling and can be restored with their UUID, history, and product state. No Redis/SQL trash backend is defined. WebUI permanent purge requires confirmation. The legacy `DELETE /api/v1/watch/{uuid}` remains permanent; Recycle Bin API operations are documented in `docs/api-spec.yaml`.

## Minimal deployment

```bash
cd ~/app/changedetection.io
mkdir -p datastore cloakbrowser-home browser-profile backups
chmod 700 cloakbrowser-home browser-profile backups
# Only when .env does not exist:
cp -n .env.cloakbrowser.example .env
# Set CLOAKBROWSER_LICENSE_KEY in .env without printing it in logs.
docker compose config --quiet
docker compose build
docker compose up -d
docker compose logs --tail=100 changedetection
```

Do not overwrite an existing `.env` or remove an existing Profile. Read [OPERATIONS.md](OPERATIONS.md) before backing up, restoring, or debugging startup failure.

## Important limits

The shared Profile deliberately shares site state; per-watch incompatible proxy/User-Agent settings cannot be isolated. In Live mode BrowserManager closes the Headless Context before opening a Headed Context with that same Profile. One persistent Profile must never have multiple simultaneous writers. The free CloakBrowser license was observed to permit one concurrent browser *session*, not only one Page; separate `html_cloakbrowser` launches may contend with that limit. CAPTCHA challenges still require the website to accept a human interaction; manual control is not a guarantee of passage.

### Historical milestone: frontend consolidation (2026-11-03)

At that historical milestone the frontend was split into focused local JS modules and CSS; it still used HTTP polling then. Subsequent V2–V6 changes added Socket.IO input/frame delivery, experimental CDP capture, diagnostic metrics and UI updates. The original HTTP endpoints, shared Profile and watch scheduling are still retained. See [MANUAL_BROWSER.md](MANUAL_BROWSER.md) for file ownership and `node --test` checks. See [STATUS.md](STATUS.md) for the Docker checks that have already passed and for the remaining fault-recovery and CDP tests.

## Git-tracked product extraction rules

The custom `Product Extractors` sidebar manages declarative JSON rules in the Docker bind mount `./extractor-rules:/extractor-rules`. Use `/product-extractors/` for JSON import/edit and dry-run; a Restock Watch can select `auto`, `rule` or `builtin`. Rule changes are detected by signature and reprocessed even when HTML is unchanged. See `extractor-rules/README.md`.

## 商品购买提醒（Stock & Price）

The intended product monitoring policy uses seven price and six stock modes, including current-state filters, stock transitions, AND/OR and cumulative percentage thresholds. First reliable measurements establish baselines. Notification layout is independent of the shared CloakBrowser Context/Page and CAPTCHA flows. See [Stock & Price rules](../product-extraction/STOCK_PRICE_RULES.md), [event and delivery semantics](../product-extraction/RESTOCK_AND_ALERTS.md), and [Telegram/product templates](../product-extraction/NOTIFICATION_TEMPLATES.md).

**Integration validation still required:** the 2026-11-04 source review found form, processor and API schema aligned on the expanded `price_mode` / `stock_mode` fields; an earlier claim of legacy schema fields is obsolete. Historical stored configurations and the live Watch/Tag/API-to-notification path still require end-to-end verification. See [RESTOCK_AND_ALERTS.md](../product-extraction/RESTOCK_AND_ALERTS.md).


**Experimental manual screen capture:** Browsers optionally supports **CDP Screencast** as a third picture source (alongside default WebSocket JPEG screenshots and HTTP compatibility polling). This is not a Headed desktop or separate browser. Consult [MANUAL_BROWSER.md](MANUAL_BROWSER.md) for fallbacks and real-Docker verification; CDP compatibility with the deployed CloakBrowser version is not yet proven.
