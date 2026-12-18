# Quickstart: Validate the redesigned admin panel

Run the following from the repository root after implementation. Use Node.js/npm, Python 3.12 or later, and a Playwright Chromium installation. The local browser suite starts both services on ports 8000 and 8001 and uses an isolated fixture database, not Home Assistant production records.

If dependencies are missing, install the repository dependencies:

```powershell
npm ci
python -m pip install --require-hashes --only-binary=:all: -r backend\requirements-test.txt
npx playwright install chromium
```

Run the targeted checks:

```powershell
npm run lint
npm test -- apps/admin/src
npm run build --workspace apps/admin
$env:GUESTPLAYER_E2E_DB = Join-Path $PWD (".data\admin-gui-" + [guid]::NewGuid().ToString("N") + ".sqlite3")
npm run test:e2e -- e2e/admin --workers=1
```

## Browser and acceptance scenarios

| Scenario | Expected result |
| --- | --- |
| Open the panel with two invitations, duplicate device labels, an unmatched device, and a deactivated device. | Layout follows the sketch. Devices appear only under their matching invitation or the unmatched section, and details distinguish duplicate names by key. Usage reflects recorded redemptions. Review light and dark themes. |
| Create from an empty overview, first using invalid values and then correcting them. | New invitation is easy to find. Errors are actionable and preserve input. The real link and QR address the same invitation; the token is not visible in overview/details. A failed QR leaves the link usable. |
| Cancel and confirm device deactivation, invitation deactivation, and permanent deletion on eligible fixtures. | Cancel changes nothing; deactivation affects only its target and preserves established invitation/session behavior; confirmed deletion removes exactly the targeted invitation and its devices. Successful changes match the state after reload. |
| Simulate load, health, and save failures; restore the service and retry the overview. | Loading and errors are distinct from an empty overview. A health failure does not hide records. Failed changes do not look saved, and pending operations cannot be submitted twice. |
| At 320px and a desktop width, complete the primary flows with the keyboard. | No horizontal scrolling; focus is visible, dialogs are dismissible, and focus returns to a sensible control. Status remains understandable without color. |
| Try the admin page without verified admin ingress and through the guest port. | The redesigned UI and its data remain inaccessible. |

For usability acceptance, record results with five representative testers following the device-finding and invitation-sharing tasks and time limits in [the spec](./spec.md#measurable-outcomes). Use a test Home Assistant installation with a configured HTTPS guest address to verify a real scan end to end.
