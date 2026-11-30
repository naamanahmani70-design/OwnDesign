# Architecture

Sources: `backend/app/`, `frontend/js/`, `supabase/migrations/`.

```
frontend/   static HTML + ES modules, no build step
backend/    FastAPI, Python 3.13, uv
supabase/   migrations and managed auth settings
```

In the cloud, each part runs as a Railway service: the frontend behind Caddy with a generated `config.js`, the
backend in a container on `$PORT` ([deployment.md](deployment.md)).

## Request path

1. The browser signs in with supabase-js (`frontend/js/api.js`). That is its only direct use of Supabase.
2. Every data call goes to the backend at `/v1/...` with `Authorization: Bearer <JWT>`.
3. `backend/app/auth.py` verifies the token and builds a per-request Supabase client carrying it.
4. Responses use the envelope `{success, data, error}` (`backend/app/responses.py`).

## Access model

- **Reads** use the caller's JWT, so Postgres row-level security decides what is visible.
- **Writes** use the service key, after the payload is validated and an RLS-scoped read confirms access.
- Role `authenticated` has SELECT only. Role `anon` has nothing.
- A new table needs: RLS enabled, a SELECT policy, explicit grants, and an isolation test.

## Tables

`studios`, `studio_memberships` (owner or designer; one owned studio per user), `studio_invites`,
`projects`, `plan_versions` (insert only, unique `(project_id, version_no)`), `audit_events` (insert only).

Phase 2 (`supabase/migrations/20261123*`): `project_briefs` (one JSON document per project),
`finish_selections` (unique per room and surface), `inspiration_assets`, `moodboard_items`,
`ai_conversations` (unique per project and user), `ai_messages`, `storage_deletions` (queue of files to remove).
Their SELECT policies go through `projects`, except conversations: only their own user reads them.

## Plan geometry

One JSON document per version, validated in `backend/app/schemas.py` and edited by pure functions in
`frontend/js/plan.js`.

```json
{ "schema": 1, "units": "cm", "rooms": [], "walls": [], "openings": [], "furniture": [] }
```

- An opening is positioned by `offset` along its wall, so it moves with the wall.
- Furniture `x`/`y` is the centre.
- Limits: 100 rooms, 1000 of each other kind, coordinates within 100,000 cm, body under 2 MB.

## Editor

`frontend/js/editor/`: `main.js` (state, tools, keyboard, save), `render.js` (SVG), `pointer.js`
(drag, draw, pan, pinch, wheel), `panel.js` (inspector and versions). The whole canvas is redrawn on
each change; the plan object is never mutated.

## Home page brick figure

`frontend/js/bricks-logic.js` holds the pure logic: brick layout on a stud grid, seeded scatter, and the loop timeline,
safe for any `t`. `frontend/js/bricks-hero.js` loads three.js with `import()`, draws merged geometry, pauses when the tab is
hidden or the canvas is off screen, and caps the pixel ratio at 2. three.js 0.180.0 is vendored in `frontend/vendor/`
(`three-0.180.0.module.min.js` and `three.core.min.js`, checksums in `vendor/README.md`, kept byte-identical by
`.gitattributes`). No backend or database change.

## API

Studios, invites, studio activity (`GET /v1/studios/{id}/audit`, the latest 10 audit events, members
only): `backend/app/routes/studios.py`. Projects, versions: `backend/app/routes/projects.py`.
Quotas: 20 projects per client per studio, 500 versions per project.

Design assistance (`backend/app/routes/design.py`, `consultant.py`, catalog in `backend/app/catalog.py`):
`GET /v1/catalog`; under `/v1/projects/{id}`: `brief`, `finishes`, `assets`, `moodboard`
(GET and PUT, assets POST and DELETE), `consultant/messages` (GET, POST), `consultant/messages/stream`
(POST, server-sent events). Every write goes through
`_writable_project`, which refuses a suspended studio.

- **Images:** private bucket `project-assets`, no storage policies. The backend checks the file's bytes
  (not the declared type), stores it under `<project_id>/<uuid>.<ext>` and returns signed URLs valid for
  10 minutes. Deleting an asset row, directly or by cascade, queues the file in `storage_deletions`;
  the backend removes queued files after an asset is deleted. The 30-image limit is enforced by a
  database trigger. The body cap is 6 MB for `POST .../assets` only, 2 MB elsewhere.
- **Consultant:** `reserve_ai_message` (database function) takes a per-user lock, counts the user's
  messages of the last 24 hours across all projects, and stores the user message before the paid call.
  The project context goes to OpenAI as a separate, escaped, untrusted input item, not in the
  system prompt. A failed call keeps its slot. The OpenAI client is a FastAPI dependency (`get_openai`)
  so tests replace it. `OPENAI_API_KEY` and `OPENAI_MODEL` are read from `backend/.env`; without a key
  the endpoint answers 503.
- **Consultant streaming:** `POST .../consultant/messages/stream` is what the page uses; the plain
  `POST .../consultant/messages` stays (same checks, shared through `_start_turn`). Every check before the
  paid call (401, 403 suspended studio, 404, 422, 503 no key, 429 cap) and a failure to open the OpenAI stream
  (502) answer as plain JSON. Then `text/event-stream` (`Cache-Control: no-store`, `X-Accel-Buffering: no`)
  with frames `event: <name>\ndata: <json>\n\n`: `delta {text}` per `response.output_text.delta`, then
  `done {messages: [user, assistant]}` after the reply is stored once (cut at 8000 characters) and audited, or
  one `error {message}` with a generic sentence on a failure, an empty reply, `response.failed`/`error` events
  or the overall 30 s limit (SDK timeout per read, a per-event deadline check, and a timer that closes a
  stalled stream at the deadline; a reply already complete is never discarded). An error stores no answer;
  the question keeps its slot. A failed audit entry is logged and `done` is still sent. **Disconnect rule:**
  if the browser goes away mid-answer, the generator is closed (`_relay`, and `_EventStream` even when the
  response is cancelled before its first frame), the OpenAI stream is closed and the partial text is stored
  when non-empty, so the thread matches what was billed. Streams run in their own thread limit
  (`STREAM_THREADS`, 8), so they cannot use up the pool shared by the sync routes; a ninth waits. Only the
  exception type is logged. The `NoStore` and `BodyLimit` middlewares are pure ASGI, so nothing buffers the stream. Frontend: `apiStream` in `api.js`,
  pure `parseSse` in `design-logic.js`; the bubble grows with `textContent` only, the log is `aria-busy`
  while it grows, and the status reads "Reply complete" at the end.
- **Frontend:** `design.html` (brief, materials, moodboard tabs), `consultant.html`; pure logic in
  `frontend/js/design-logic.js`.
