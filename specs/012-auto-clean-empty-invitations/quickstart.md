# Quickstart: Verify Auto-cleaning

These are verification steps for the implemented feature, not commands that demonstrate the feature before implementation.

## Prerequisites

Use Python 3.12+, Node.js with npm, and an isolated GuestPlayer instance or the repository test fixtures. Run from the repository root. If dependencies are missing, install them with `npm ci` and `python -m pip install --require-hashes --only-binary=:all: -r backend/requirements-test.txt`. Install Playwright Chromium with `npx playwright install chromium` if it is missing.

## Automated verification

```powershell
python -m pytest backend\tests\contract\test_admin_config_api.py backend\tests\contract\test_admin_invitations_api.py backend\tests\integration\test_concurrency.py backend\tests\integration\test_migration_lifecycle.py backend\tests\unit\test_invitations.py
npm test -- apps/admin/src/App.test.tsx
npm run typecheck
npm run build --workspace apps/admin
npm run test:e2e -- e2e/admin/configuration.spec.ts
```

The implementation should extend these suites for configuration validation and field isolation, upgrade defaults, footer setup and failed saves, startup and interval behavior, and cleanup eligibility. Use explicit times and controlled transaction ordering: exercise just below and exactly at the delay, future-start and still-valid invitations, inactive linked devices, no matches, and both outcomes of a competing join or settings save. Do not make automated tests wait a real minute. Run the existing formatter/linter on the changed paths.

## Admin journey

1. In a fresh or upgraded isolated instance, open the admin panel. Try to turn on **Auto-cleaning** beside **Dashboard invitation**. Verify that properties open and the switch remains off. Reject invalid input, then save **1** minute and turn the switch on separately.
2. Create two invitations valid for at least 10 minutes. Join one from a guest device, and leave the other empty. Close the admin panel. After two minutes, reopen it: the empty invitation is gone, the linked invitation remains, and its guest still has access. Repeat for a dashboard-generated invitation.
3. Turn Auto-cleaning off and restart GuestPlayer. Verify it is still off and the saved delay is still **1**. Create a valid empty invitation and verify it remains after two minutes. Turn Auto-cleaning back on; it should be gone after the next cleanup check and panel reload.

See the [admin contract](contracts/admin-auto-cleaning.md) and [data model](data-model.md) for exact boundaries and compatibility behavior.
