# Validation Quickstart: Fast Invitations

These are verification steps for the feature once implemented, not results from the planning phase.

## Local regression checks

From the repository root with Python 3.12, Node.js 22, and the repository's existing development dependencies:

```powershell
python -m pip install -r backend\requirements-test.txt
npm ci
$env:GUESTPLAYER_DB = Join-Path $env:TEMP ("guestplayer-qr-tests-" + [guid]::NewGuid() + ".sqlite3")
python -m pytest backend\tests\contract\test_admin_config_api.py backend\tests\contract\test_admin_invitations_api.py backend\tests\contract\test_invitation_redemption.py backend\tests\integration\test_migration_lifecycle.py backend\tests\integration\test_concurrency.py backend\tests\unit\test_invitations.py
npm test -- apps/admin/src
npm run typecheck
npm run build
```

Extend the targeted suites with the trigger, configuration, migration, and dashboard cases defined in the [plan](./plan.md). The local tests should use the existing ingress identity fixtures; validate Supervisor forwarding with the real instance below. Exercise the existing Playwright admin invitation flow with `npm run test:e2e -- e2e/admin/invitations.spec.ts` after building the frontends and installing the project's Playwright browser if it is missing.

## Home Assistant verification

Use a test Home Assistant system with Supervisor 2026.10.4 or later, the installed GuestPlayer add-on, a reachable HTTPS guest-facing address, and two test accounts: one allowed GuestPlayer administrator and one not authorized. Configure the dashboard trigger as described in the [dashboard contract](./contracts/dashboard.md).

1. On a clean or upgraded installation, open the dashboard signed in as the allowed administrator. Confirm opening or refreshing it does not create an invitation. Trigger while disabled and confirm a clear failure with no new invitation.
2. In GuestPlayer settings, enable the preset for **15 minutes**, **2 uses**, and **Playback control**. Restart the add-on; confirm the settings remain. Attempt an invalid save (for example 17 uses), then confirm the valid preset is unchanged.
3. Generate twice from the dashboard. Verify each result has a different scannable guest link, an immediate start, a 15-minute window, 2 uses, and only the selected grant. Verify a redemption consumes a use and the same invitation cannot admit a third fresh device. Check each resulting invitation also appears in the normal admin list.
4. Change the preset; verify the next result uses the new settings and prior invitations do not change. Disable fast generation, verify no new row is created, and confirm manual invitations still work. Scan a revoked or expired invitation and confirm no guest access.
5. Try as the unauthorized account, signed out, with an unavailable ingress session, and with a deliberately mismatched expected user in a contract test. Verify no invitation or stale link is exposed. An expired cookie must be replaced with a fresh session before creation. Verify an invalid guest-facing address reports a setup error without creating a row. Force a QR rendering failure after successful creation in a frontend test; confirm the new link remains copyable.
6. With HA and the add-on reachable, block internet access and confirm generation and QR display still work. On an already-open dashboard, time 20 generation clicks through QR display and require at least 19 results within one second. For manual creation, separately time 20 QR results from the appearance of the invitation result to image readiness, with the same threshold.
7. Display ten sample images without cropping, scan each with two phone camera apps, and compare the exact guest URLs. Have five Home Assistant administrators follow the manual export guidance; at least four must place an image on a second dashboard within two minutes on their first attempt without re-entering the link. Verify a downloaded QR remains paired with its original invitation after issuing another.
