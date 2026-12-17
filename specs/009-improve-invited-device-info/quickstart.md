# Quickstart: Validate Invited Device Information

## Prerequisites

From the repository root with Python 3.12+, Node, and the repository's test dependencies installed (see [README](../../README.md)), install Playwright Chromium if needed with `npx playwright install chromium`. Use a disposable add-on/database and a trusted HTTPS public URL for the manual browser checks; administrator access is via Home Assistant ingress.

## Automated checks after implementation

```powershell
$env:PYTHONPATH = (Resolve-Path .\backend).Path
$env:GUESTPLAYER_DB = Join-Path ([System.IO.Path]::GetTempPath()) "guestplayer-$(New-Guid).sqlite3"
python -m pytest -q backend\tests\unit\test_device_summary.py backend\tests\unit\test_access_tokens.py backend\tests\contract\test_invitation_redemption.py backend\tests\contract\test_admin_invitations_api.py backend\tests\integration\test_invitation_redemption_journey.py backend\tests\integration\test_migration_lifecycle.py
Remove-Item Env:GUESTPLAYER_DB
ruff check backend
npm run typecheck
npx tsc --noEmit --project apps\admin\tsconfig.json --types vite/client,vitest/globals,@testing-library/jest-dom
npm test -- admin
npx prettier --check apps\admin\src\components\DeviceList.tsx
npm run build --workspace apps/admin
$env:GUESTPLAYER_E2E_DB = Join-Path ([System.IO.Path]::GetTempPath()) "guestplayer-e2e-$(New-Guid).sqlite3"
npm run test:e2e -- --workers=1 invitations.spec.ts redaction.spec.ts
Remove-Item Env:GUESTPLAYER_E2E_DB
```

Use synthetic requests to verify full hints, GREASE and reordered brands, partial or absent metadata, malformed and oversized headers, and no extra record on rejection or reuse. Include legacy migration and a known UTC instant that crosses a calendar boundary in the test browser time zone. The local Playwright setup exercises display and access behavior; it does not prove real HTTPS hint negotiation.

## Manual acceptance scenarios

1. Create a multi-use invitation. Open it in a fresh supported Chromium profile on hardware known to report a model (for example, Chrome on Android), with guest developer tools open. Check that the HTTPS landing response opts in and the original POST may carry the requested hints; there is no extra request to collect or retry for metadata. Confirm the player opens without input and the first load of Devices shows the [contracted format](contracts/invited-device-info.md).
2. Open the same invitation in a fresh Safari or Firefox profile. Confirm the player still opens, the first Name line is `Unknown`, and any recognized system and browser details appear on the second line. Compare Joined with the corresponding local time; an admin on another time zone should see the same instant represented locally.
3. Reopen the link in a recognized browser session. Its entry, join time, and usage count are unchanged. For distinct registrations that share a label, deactivate one by its key and confirm only that device loses access. Try a rejected invitation and verify no new row.
4. Upgrade a disposable pre-feature database and verify the legacy label, original invitation join time when valid, and actions remain intact. A guest or unauthenticated viewer cannot read the administrator's device details.

**SC-003 usability rerun (T025, 2026-12-17): PASS.** The reported result was 5 of 5 administrators identifying the target device among three entries within 30 seconds, exceeding the 4-of-5 threshold.
