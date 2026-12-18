# Quickstart: Verify source-specific invitation cleanup

Run after implementation from the repository root with Python 3.12+, Node.js/npm, Playwright Chromium, and an isolated test database or add-on instance. If dependencies are missing, use `npm ci`, `python -m pip install --require-hashes --only-binary=:all: -r backend/requirements-test.txt`, and `npx playwright install chromium` as needed.

## Automated verification

```powershell
python -m pytest backend\tests\contract\test_admin_config_api.py backend\tests\contract\test_admin_invitations_api.py backend\tests\integration\test_concurrency.py backend\tests\integration\test_configuration_journey.py backend\tests\integration\test_admin_invitations_journey.py backend\tests\integration\test_migration_lifecycle.py backend\tests\unit\test_invitations.py
npm test -- apps/admin/src/App.test.tsx apps/admin/src/components/InvitationOverview.test.tsx
npm run lint
npm run build --workspace apps/admin
npm run test:e2e -- e2e/admin/configuration.spec.ts e2e/admin/invitations.spec.ts
```

Use fixed times to test just below and exactly at each cutoff, in both delay orderings, without waiting a real minute in automated checks. Include known-source invitations with associated inactive devices and unknown-source invitations. Verify the migration for an enabled upgrade, a disabled upgrade with an existing delay, and fresh setup. Check that failing validation cannot partially update settings and that old update shapes preserve the new value. Exercise transaction ordering with a competing join or settings save.

## Admin journey

1. With Auto-cleaning off and at least one delay missing, try to enable it. Verify the setup guidance and that the switch stays off. Save an add-on delay of 3 minutes and a dashboard delay of 1 minute; saving alone must not enable cleanup.
2. With both invitations still valid for at least 10 minutes, create one directly in the add-on and one through **Dashboard invitation**. Reload and verify only the dashboard card is slightly lighter and labeled. Check that status text and controls remain readable on both cards.
3. Keep both empty, enable Auto-cleaning, and verify on refresh after the first check at or after 1 minute of age, but before 3 minutes, that only the dashboard invitation has gone. After the first check at or after 3 minutes, the add-on invitation should also be gone. Repeat with delays reversed.
4. Turn Auto-cleaning off and restart. Verify both values persist and no new unexpired invitation is age-cleaned. On an upgrade fixture that previously had cleanup enabled, verify both inputs initially match the previous delay and that an unexpired unknown-source invitation survives age cleanup.

See the [admin contract](contracts/admin-invitation-cleanup.md) and [data model](data-model.md) for precise rules.
