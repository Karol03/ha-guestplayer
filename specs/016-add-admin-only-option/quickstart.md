# Quickstart: Validate Admin Only Panel Access

## Local checks

Run from the repository root with Python 3.12 and Node 22. Install the existing locked dependencies into a Python virtual environment and the npm workspace if absent. Use Bash on Linux or WSL for the shell check. Install nginx with the real-IP module to run the existing proxy regression tests.

```sh
python -m pip install --require-hashes --only-binary=:all: -r backend/requirements-test.txt
npm ci
python -m pytest backend/tests/contract/test_admin_only_options.py backend/tests/contract/test_admin_config_api.py backend/tests/contract/test_admin_health_api.py backend/tests/contract/test_admin_invitations_api.py backend/tests/contract/test_supervisor_ingress.py backend/tests/integration/test_configuration_journey.py backend/tests/integration/test_app_isolation.py backend/tests/integration/test_invitation_redemption_journey.py backend/tests/integration/test_nginx_public_limits.py
bash -n start.sh
ruff check backend/app/auth/admin.py backend/app/auth/admin_mode.py backend/app/admin_app.py
npm exec -- vitest run apps/admin/src/dashboard/FastInvitationCard.test.ts apps/admin/src/App.test.tsx
npm run typecheck
npm run build --workspace apps/admin
docker build -t guestplayer:admin-only .
```

Use the existing test files for the mode matrix, invalid or missing configuration, role and identity rejection, maintenance restrictions, and guest/admin isolation. Confirm the manifest and both localized descriptions load correctly in Home Assistant.

## Home Assistant validation

Install the feature build on a Home Assistant test instance with Supervisor 2026.10.4 or newer. Enable the add-on's sidebar entry. Use separate browser profiles for an allowed administrator, a regular user, and a signed-out visitor. Start with a working guest URL, a valid invitation, and an authorized guest device.

1. **On/default**: Leave **Admin only** on and start the add-on. The administrator opens the panel and manages an invitation. The regular user cannot use the panel even if the sidebar entry is visible. Verify an existing installation with the option omitted behaves the same.
2. **Off**: Turn the option off and restart. In the regular user's browser, open GuestPlayer from the sidebar, create an invitation, view or manage a test device, and change a guest player setting. Confirm the signed-out visitor cannot open the panel. Check the [contract](./contracts/admin-panel-access.md) for administrator-only maintenance.
3. **Back on**: Restore the test guest settings, turn the option on, and restart. Reload the regular user's already-open panel: access is denied. The administrator can still manage invitations, and any preexisting administrator allow-list still applies.
4. **Guest isolation**: In both modes verify that a valid guest invitation can be redeemed and an authorized guest can use the player. A guest without authorization still cannot use the player, and the public guest address does not serve the admin panel.

If a dashboard invitation embed is used in the test instance, also verify it in an existing authenticated Home Assistant ingress session for each eligible role. Opening a generic iframe without a valid ingress session is not an access path.
