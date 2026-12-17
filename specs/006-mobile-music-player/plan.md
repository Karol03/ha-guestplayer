# Implementation Plan: Mobile Music Player App

**Branch**: `006-mobile-music-player` | **Date**: 2026-12-17 | **Spec**: [spec.md](./spec.md)

## Summary

Rework the existing guest player SPA (`apps/player`) into a single mobile-first screen with a fixed vertical order:

1. Artist and title
2. Track progress (elapsed/total)
3. Buttons: previous, play/stop, next
4. Volume bar
5. Search-and-add input (only with `queuing`)
6. Queue of all added tracks (only with `queue_visibility`)

Privilege gating is rendered from `/session` privileges and enforced by the existing backend (`ma_proxy` already returns an empty queue without `queue_visibility`; `search`/`add_to_queue` require `queuing`). Layout uses dynamic viewport units, safe-area insets, and 44 px touch targets.

Spec delta: the user input brings search-and-add into scope (spec Assumptions excluded search), and the layout order supersedes the spec's cover-art-first/separate queue view wording (cover art is optional, shown only as a placeholder-capable thumbnail if kept).

## Technical Context

**Language/Version**: TypeScript (React + Vite) frontend; Python FastAPI backend (existing, minimal/no change)

**Primary Dependencies**: React, Vite, `@guestplayer/shared`; no new dependencies (plain CSS: `dvh`, `env(safe-area-inset-*)`, `prefers-color-scheme`)

**Storage**: N/A

**Testing**: Vitest + Testing Library (`apps/player/src/App.test.tsx`), Playwright (`e2e/player/player.spec.ts`) with mobile viewports, existing pytest contract tests for privilege filtering

**Target Platform**: Mobile browsers (320 px+, portrait/landscape); tablet/desktop remain usable

**Project Type**: Web application (`apps/player` + existing `backend`)

**Performance Goals**: Feedback <1 s, external changes visible <3 s, usable <3 s

**Constraints**: No horizontal scroll; main block fits viewport height; only search results/queue scroll; controls disabled when offline

**Scale/Scope**: One screen, ~5 components, one stylesheet

## Constitution Check

| Principle | Assessment |
|---|---|
| I Clear design | Pass: one component per section, one `can()` privilege helper |
| II Tests | Pass: component tests for order/gating/offline; Playwright viewport tests |
| III Safe evolution | Pass: no API changes; existing contracts reused |
| IV Quality gates | Pass: vitest, tsc, prettier, pytest contract tests |
| V Simplicity | Pass: no new libraries or speculative features |

Post-design re-check: pass; no violations.

## Project Structure

### Documentation

```text
specs/006-mobile-music-player/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/ui-contract.md
└── tasks.md   # via /speckit-tasks
```

### Source Code

```text
apps/player/
├── index.html                      # viewport-fit=cover, color-scheme meta
└── src/
    ├── App.tsx                     # state, socket, layout order, offline handling
    ├── styles.css                  # NEW: mobile layout, safe areas, dvh, themes
    ├── components/
    │   ├── NowPlaying.tsx          # artist, title, progress, empty/offline states
    │   ├── PlaybackControls.tsx    # previous, play/stop, next, volume bar
    │   ├── SearchAdd.tsx           # NEW: split from QueueView; gated by queuing
    │   └── QueueView.tsx           # queue list only; gated by queue_visibility
    └── App.test.tsx
e2e/player/player.spec.ts           # viewport + privilege scenarios
```

**Structure Decision**: Keep existing `apps/player` + `backend`; split search/add out of `QueueView` so each privilege gates exactly one section.

## Complexity Tracking

No violations.
