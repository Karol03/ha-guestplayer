# Implementation Plan: Update Admin Panel GUI

**Branch**: `master` (current checkout; `010-update-admin-panel-gui` is the Spec Kit feature identifier) | **Date**: 2026-12-18 | **Spec**: [spec.md](./spec.md)

## Summary

Adapt `apps/admin/sketch` into the existing Home Assistant admin application: compact branded header with health control, invitation cards with device tiles, contextual dialogs, a new-invitation action, and a guest-player footer switch. Keep real records, sharing credentials, and access controls on the existing authenticated paths. Do not ship the sketch's mock data, unblocking action, or defaults.

## Technical Context

**Language/Version**: TypeScript 5.7, React 19, CSS; existing Python 3.12+ backend unchanged.

**Primary Dependencies**: Vite 6, existing shared admin contracts and API client, existing `qrcode` dependency; native dialog controls and locally bundled SVG icons.

**Storage**: Existing SQLite records remain authoritative; no migrations or new persistence.

**Testing**: Vitest and Testing Library for rendering, mapping, and mutation states; Playwright for real admin flows, keyboard/focus, narrow screens, and ingress regression.

**Target Platform**: Home Assistant ingress in desktop and mobile browsers, including light and dark schemes and 320px-wide views.

**Project Type**: UI refresh in the existing admin web workspace.

**Performance Goals**: Preserve the existing request footprint on initial load; group the overview in one pass over devices and render all devices without truncation. Use the spec's usability targets as acceptance measures.

**Constraints**: No new packages, public routes, storage, privilege defaults, or authorization changes. Do not move invitation secrets beyond the successful creation result.

**Scale/Scope**: One admin overview, its contextual dialogs, and directly affected documentation and tests. Existing guest player and backend flows are out of scope.

## Constitution Check

| Principle | Before research | Post-design |
| --- | --- | --- |
| Clear, Maintainable Design | Keep the current app and identify view boundaries. | Pass: app owns data loading and mutations; grouping and presentation do not own service calls. |
| Correctness Through Tests | Plan focused tests for changed behavior. | Pass: [quickstart](./quickstart.md) covers success, errors, lifecycle edge cases, and access isolation. |
| Safe Evolution | Treat the sketch as visual guidance, not a behavior replacement. | Pass: [UI contract](./contracts/admin-panel.md) preserves existing lifecycle actions, invitation defaults, QR/link output, and ingress behavior. |
| Quality Gates | Use repository tooling. | Pass: validation commands are recorded; execution belongs to implementation. |
| Simplicity and Documentation | Avoid a second app or a new stack. | Pass: reuse current styles entry point, API helpers, and generator logic; update the administrator instructions to match the new overview. |

No exceptions or unresolved clarifications.

## Project Structure

### Documentation (this feature)

```text
specs/010-update-admin-panel-gui/
  spec.md
  plan.md
  research.md
  data-model.md
  quickstart.md
  contracts/admin-panel.md
```

### Source Code (repository root)

```text
apps/admin/
  sketch/                      # Visual reference, not a runtime entry point
  src/
    App.tsx                    # Data, mutations, dialog selection
    App.test.tsx
    components/                # Cards, details, confirmations, existing form
    services/                  # Existing ingress-aware requests and URL helper
    styles/admin.css
packages/shared/src/contracts.ts # Existing record definitions
e2e/admin/                     # Targeted browser journeys
DOCS.md                        # Administrator-facing instructions
```

**Structure Decision**: Update the existing React panel and stylesheet. Replace the separately rendered table views with grouped cards and details, reusing their formatting and action rules. Keep the existing endpoints and form submission logic.

## Design Sequence

1. Establish the overview projection and visual shell: invitation cards, status and usage, complete device grids, unmatched devices, responsive layout, and accessible details dialogs.
2. Move invitation creation and sharing into the dialog; retain validation and sharing output independently of overview refresh. Add contextual destructive actions with distinct confirmation copy and preserve lifecycle guards.
3. Add independently loaded health and configuration states, retryable overview errors, and a confirmed guest-player switch. Refresh affected overview data after mutations without conflating a refresh failure with a failed save.
4. Update repository documentation and the targeted component and browser journeys against the UI contract.
