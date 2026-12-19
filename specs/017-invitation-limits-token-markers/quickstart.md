# Quickstart: Validate Invitation Limits and Token Markers

## Prerequisites

Use Python 3.12+, Node.js/npm and Playwright's Chromium. From the repository root, install test dependencies when not already present:

```powershell
python -m pip install --require-hashes --only-binary=:all: -r backend\requirements-test.txt
npm ci
npx playwright install chromium
```

Use isolated SQLite fixtures and the repository's Music Assistant test doubles. Do not run capacity tests against a live installation.

## Run focused suites

```powershell
python -m pytest backend\tests\integration\test_migration_lifecycle.py backend\tests\integration\test_concurrency.py backend\tests\contract\test_admin_invitations_api.py backend\tests\contract\test_invitation_redemption.py backend\tests\unit\test_ma_proxy_authorization.py backend\tests\integration\test_ma_state_fanout.py backend\tests\contract\test_playback_websocket.py
npm test -- InvitationGenerator FastInvitationCard InvitationOverview QueueView
npm run lint
npm run build
npm run test:e2e -- invitations.spec.ts overview.spec.ts player.spec.ts
```

## Acceptance runs

| Scenario | Expected outcome |
|----------|------------------|
| Configure manual invitations and dashboard presets with 0, 1, 32 and 33. Race two redemptions for the last slot of a 32-device invitation. | 0 and 33 are rejected; 1 and 32 are accepted. Exactly one redemption gets the last slot. Retry with an existing session without consuming another use. |
| Race manual and dashboard requests with 15 retained groups; retry at 16, then permanently remove one group and retry. | Only one creator succeeds in the race. Both flows reject at 16. One replacement succeeds after removal; deactivation that retains a group does not free it. |
| Populate 16 groups with 32 devices each, including duplicated names. Reopen the overview; deactivate one device and permanently remove a different record. | All 512 pairs are distinct and stable; deactivation does not free a pair. The removed record's pair can be reassigned. Force an otherwise valid redemption with a full marker pool and a free invitation slot; no use is consumed. |
| Upgrade populated prior-version fixtures containing active, inactive, unmatched, and tokenless devices. Repeat with 513 token-bearing rows. | The supported upgrade preserves existing sessions and references, including groups above 16, and marks token-bearing rows only. The overflow upgrade reports required cleanup and leaves schema/version and records untouched. The previous release can manage the untouched data. |
| Add a track and a multi-track selection in a stable queue, move a marked item, then exercise external writes, a rejected or timed-out add, and a known ambiguity. | Consistently matched rows show the same marker as their contributor's device tile. Markers follow item IDs; unknown or ambiguous rows remain unmarked. Verify state/queue/WebSocket parity, queue visibility gating and no identity or credential leakage. |
| View marked rows on mobile and desktop, including IDs 16–18. | All marks have the same fixed dimensions and exact catalog geometry and stroke. Title/artist typography, drag, keyboard actions and queue controls are unchanged. |

Before upgrading an actual installation, back up GuestPlayer and review its retained token count. If above 512, stay on the previous release and use existing supported invitation removal/cleanup before retrying. If the upgrade has already stopped at preflight, return to the previous release using the unmodified data or restore the pre-upgrade backup before cleanup. Do not delete records automatically.
