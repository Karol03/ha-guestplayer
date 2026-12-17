# Research: Home Assistant Music Player Add-on

## Home Assistant add-on integration

**Decision**: Serve the administrator frontend through Home Assistant Supervisor ingress with
`panel_admin: true`, and serve the mobile player through a separately routed `guestplayer.`
origin. The backend treats ingress identity as an input only from the Supervisor listener and
enforces administrator authorization on every privileged HTTP and WebSocket operation. The public
listener has no admin routes and does not trust ingress headers.

**Rationale**: Ingress provides the required Home Assistant-site access path and installation-aware
prefixing, but sidebar visibility and ingress headers do not prove administrator role. A separate
listener is required for the requested subdomain, and internal network reachability is not an
authorization boundary.

**Alternatives considered**: Exposing both frontends publicly was rejected because it violates the
admin-only access requirement. Relying only on `panel_admin` or hiding admin routes in the frontend
was rejected because authorization must be server-side. Home Assistant OAuth with PKCE is selected
for player users; the ingress administrator path additionally requires an app-configured
administrator allowlist and fails closed when identity is missing or not allowed.

**Sources**:

- https://contributors.home-assistant.io/apps/guides/ingress/
- https://contributors.home-assistant.io/apps/reference/configuration/#ingress
- https://contributors.home-assistant.io/apps/guides/security/
- https://contributors.home-assistant.io/core/internals/auth-api/

## FastAPI and SQLite

**Decision**: Use synchronous SQLAlchemy sessions with synchronous FastAPI routes for database
operations, one session per request or operation, and a single application worker. Configure SQLite
with WAL, foreign keys on every connection, a finite busy timeout, and short transactions. Use
Alembic migrations and persist the database directory under `/data`; use the SQLite backup API or
`VACUUM INTO` for backups.

Playback state stores a revision, track, status, position anchor, timestamp, volume, and queue.
Commands update with an expected revision and return a conflict plus current state when stale.
After commit, the service broadcasts a revisioned snapshot over authenticated WebSockets. Clients
discard older revisions and reconcile after reconnect; slow consumers are disconnected.

**Rationale**: This keeps the architecture small and maintainable while respecting SQLite's
single-writer behavior. Revisioned state prevents silent lost updates between mobile clients and
avoids writing a database row on every playback tick.

**Alternatives considered**: Async SQLAlchemy with `aiosqlite` was rejected for the initial design
because it adds complexity without removing SQLite's single-writer limit. Last-write-wins was
rejected because stale playback controls would be difficult to explain to users. Multiple workers
were rejected until shared pub/sub is required by scale.

**Sources**:

- https://fastapi.tiangolo.com/async/
- https://fastapi.tiangolo.com/advanced/websockets/
- https://www.sqlite.org/wal.html
- https://www.sqlite.org/isolation.html
- https://alembic.sqlalchemy.org/en/latest/batch.html

## Frontend workspaces

**Decision**: Use two independent Vite React TypeScript applications under `apps/player` and
`apps/admin`, with npm workspaces, one committed root lockfile, and a small shared package for
request/response types and non-sensitive utilities. Use relative `/api` requests, a development
proxy, and production reverse-proxy routing. Use vanilla CSS with shared custom properties and
responsive layouts; no UI component framework.

**Rationale**: Independent builds preserve the distinct deployment and access boundaries while
sharing only stable contracts. A single lockfile makes package installation reproducible. Relative
requests avoid embedding deployment secrets or environment-specific API origins.

**Alternatives considered**: A single frontend bundle was rejected because it complicates the
admin-only deployment boundary. Separate repositories were rejected because the backend contract
and release lifecycle are initially shared. A CSS framework was rejected because the requirement
specifies vanilla styling.

**Sources**:

- https://vite.dev/guide/
- https://vite.dev/config/server-options#server-proxy
- https://docs.npmjs.com/cli/v11/using-npm/workspaces/
- https://vitest.dev/guide/
- https://playwright.dev/docs/best-practices
- https://www.w3.org/WAI/WCAG22/Understanding/reflow.html

## Resolved planning assumptions

- The `guestplayer.` hostname is provided by the deployment's DNS/TLS reverse proxy; the add-on
  documents the required route but does not create DNS records.
- Home Assistant OAuth with PKCE authenticates player users. The admin panel requires ingress plus
  an explicitly configured administrator identity allowlist; the backend never treats a browser
  route guard as authorization.
- The initial add-on uses one worker so the in-memory WebSocket registry remains correct. A future
  multi-worker deployment requires a shared notification mechanism before it is enabled.
- The requested “vanila” frontend styling is interpreted as vanilla CSS used with React and
  TypeScript, not a second vanilla-JavaScript frontend.
