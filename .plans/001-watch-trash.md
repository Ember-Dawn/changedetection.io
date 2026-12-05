# Watch Recycle Bin

Status: Blocked

## Requirements

- Provide a recoverable recycle bin for Watches deleted through the WebUI, including single and bulk delete.
- Recycle Bin entries are excluded from active Watch listing, scheduling, queueing, health counters, and notifications.
- Users can list trashed Watches, restore one, permanently delete one, and empty the Recycle Bin.
- Restore the original UUID, Watch configuration, history, snapshots, and product price/stock baseline. Reject UUID collisions without overwriting an active Watch.
- Retain the existing authenticated API `DELETE /api/v1/watch/{uuid}` as permanent deletion for compatibility. Document this distinction and add explicit authenticated Recycle Bin API operations for listing/restoring/purging as appropriate to the current API conventions.
- Do not add automatic expiration in this iteration. Keep `delete('all')` as a permanent-delete/test cleanup operation unless its callers require otherwise.
- Require explicit confirmation for permanent deletion and emptying. Preserve authentication/CSRF protections on WebUI mutation routes.
- Update relevant project documentation and changelog. Do not claim Docker or browser end-to-end acceptance without running it on the operator's deployment.

## Design

- Current implementation: `ChangeDetectionStore` owns active Watch objects in `self.__data['watching']`. File storage is `{datastore}/{uuid}/watch.json` plus history/assets; `_load_watches()` scans normal Watch directories; `_delete_watch()` recursively removes the directory. The WebUI single delete route and `_handle_operations('delete', ...)` call `datastore.delete()`. API `Watch.delete()` also calls it. `Watch.data_dir` is derived from the datastore root and UUID. The watchlist and queue/worker lifecycle rely on `watch_deleted` signals.
- Implement explicit datastore lifecycle operations for soft delete, listing trashed entries, restore, and permanent purge; keep physical storage and active in-memory membership consistent. Use a dedicated trash storage area or equivalent persisted representation that is excluded from normal Watch loading. Ensure trash entries can be displayed without treating them as active Watches or pointing history access at a missing active directory.
- On soft delete, coordinate with queued/running checks using existing queue/worker mechanisms and signals so an in-flight completion cannot recreate data or emit post-deletion notifications. Emit appropriate UI refresh/stat signals. Preserve the Watch directory contents for restoration.
- Restore the original UUID and move/rebind storage so `Watch.data_dir` resolves correctly. Validate UUID collision and filesystem operation failures before mutating active state; failures must leave the entry recoverable.
- WebUI single and bulk delete use soft delete. Add a Recycle Bin page reachable from the existing sidebar, with list, restore, permanent delete and empty actions. Use app-styled accessible confirmation for destructive permanent actions.
- Keep API DELETE's permanent behavior, and add dedicated authenticated API operations with request/response schemas and documentation for Recycle Bin actions. Preserve existing API clients' semantics.
- Keep implementation limited to the current file-backed datastore; do not create speculative Redis/SQL implementations. Review `DataStore`/`FileSavingDataStore` abstractions and state the supported backend boundary clearly.
- Relevant paths include `changedetectionio/store/__init__.py`, `changedetectionio/store/base.py`, `changedetectionio/store/file_saving_datastore.py`, `changedetectionio/model/__init__.py`, `changedetectionio/blueprint/ui/__init__.py`, `changedetectionio/blueprint/watchlist/`, `changedetectionio/templates/sidebar-nav.html`, `changedetectionio/api/Watch.py`, API route/schema registration and `docs/api-spec.yaml`, related tests, and relevant current docs plus `docs/cloakbrowser/CHANGELOG.md` only if that remains the repository's cross-cutting current change log. Inspect actual route registration and current documentation before editing.
- No plan dependencies.

## Implementation

- [x] Trace queue cancellation, active worker completion, delete signals, API registration/validation and datastore loading; record the chosen race-safe lifecycle in code and tests.
- [x] Implement persistent trash storage and datastore soft-delete/list/restore/purge operations, including legacy compatibility, collision handling, and recoverable filesystem errors.
- [x] Wire WebUI single and bulk delete to soft delete; add authenticated Recycle Bin list/restore/permanent-delete/empty flows and accessible destructive confirmations.
- [x] Preserve API `DELETE` as permanent deletion; add explicit authenticated Recycle Bin API routes and schemas without changing existing client semantics.
- [ ] Add focused tests for persistence across restart, active-list exclusion, queue/running-check races, restore with history/baselines preserved, UUID collision, purge/empty, UI routes and API compatibility. Datastore and queue contract tests were added; UI/API route coverage and execution remain outstanding.
- [x] Update relevant documentation and changelog, then review the complete diff for unrelated changes.

## Validation

- Run focused datastore, Watch deletion, queue/worker, UI, and API tests covering the checklist above; add tests where coverage is absent.
- Run applicable Python syntax checks and API schema validation/test suite used by this repository.
- Confirm after restart that trashed Watches remain in the Recycle Bin and do not enter active scheduling; confirm restored Watches retain UUID, snapshots, configuration and product alert state.
- Confirm API `DELETE /api/v1/watch/{uuid}` remains permanent, and the new Recycle Bin API endpoints are authenticated and documented.
- Browser UI acceptance (single/bulk delete, restore, permanent delete and empty confirmations) should be checked locally where feasible; deployment-specific Docker acceptance remains for the operator.

## Execution Result

Implementation is in place for the file-backed datastore. Added focused tests for restart persistence, active-list exclusion, history/product state restoration, collision and filesystem failures, purge/empty, lifecycle lock coordination, permanent `delete('all')`, and queue removal. `python -m py_compile` passed for changed Python modules and the new test module; `git diff --check` passed. The unittest suite could not start because the active Python environment is missing `loguru`. API schema validation could not run because PyYAML/OpenAPI validation dependencies are unavailable, and Docker acceptance could not run because no Docker daemon is available. UI/API route tests have not yet been added. Resume in a dependency-complete environment, add and run the missing route tests, run the focused suites and API schema validation, then perform local UI acceptance. No deployment-specific behavior is claimed as verified.
