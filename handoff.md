# Workflow Reliability Handoff

- Scope: one workflow path, one trigger type, one export of run history.
- Input used: CSV export, sample payloads, screenshots of failed steps, and expected end state.
- Checks run:
  - run IDs present and unique
  - triggers present
  - allowed status values only
  - failed rows with error code
  - retried rows with `attempt > 1`
  - duplicate idempotency keys highlighted
  - slow runs highlighted above threshold
- First pass outcome:
  - isolate duplicates, blank triggers, invalid statuses, and slow paths before changing business logic
  - keep dedupe/retry fixes separate from mapping fixes
  - rerun the same export after each focused change
- Remaining risk:
  - CSV-only evidence does not prove queue depth, platform rate limits, hidden branch logic, or credential issues
  - live webhook payloads and platform logs still matter before rollout
