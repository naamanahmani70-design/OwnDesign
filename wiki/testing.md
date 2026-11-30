# Testing

Sources: `backend/tests/`, `frontend/tests/`.

```sh
cd backend  && uv run pytest     # unit + integration (real dev Supabase) + browser E2E
cd frontend && npm test          # plan logic, node --test
```

First E2E run needs `uv run playwright install chromium`. Integration and E2E tests are skipped when
`backend/.env` is missing. They create users at `*@owndesign-test.example.com` and delete them afterwards.

## Suites

| File | Kind | Covers |
|---|---|---|
| `backend/tests/test_geometry.py` | unit, edge | geometry validation: bounds, duplicates, openings outside walls |
| `backend/tests/test_api.py` | integration, edge | auth, studios, invites, projects, versions, isolation, quotas, 413 on chunked upload, studio activity (members only) |
| `backend/tests/test_e2e.py` | end to end, edge | client journey (portal, wizard, editor, sign-up, save, reload); designer journey (studio dashboard metrics, invite, project cards, search, activity, edit a client's project); portal entry points (personal invite, blank canvas, invalid links, markup and long names) |
| `backend/tests/test_hardening.py` | unit, edge | `ENVIRONMENT` setting, API docs hidden in production, `no-store` on responses and preflights |
| `backend/tests/test_deploy_config.py` | unit, edge | cloud frontend's `config.js` generator: missing, empty, malformed, injected, secret and JWT values, key length bounds, repeated runs (needs `sh`) |
| `backend/tests/test_deployed.py` | smoke | a deployed environment: health, CORS, headers, `config.js` without secrets, API docs; skipped unless `DEPLOY_SITE_URL` and `DEPLOY_API_URL` are set |
| `backend/tests/test_e2e_home.py` | end to end, edge | home page brick figure: canvas drawn, no console errors, static with reduced motion, removed without WebGL, no horizontal scroll at 375 px; needs only the static server |
| `backend/tests/test_consultant.py` | integration, edge | consultant (plain endpoint) with a fake OpenAI client: context, privacy, cap, failure, injection, tag escaping |
| `backend/tests/test_consultant_stream.py` | integration, edge | streamed consultant with a fake streaming client: delta order, stored reply, headers, markup as data, incomplete, 8000-character cut, empty/blank/exception/failed/error-event, 502 before the stream, time limit, disconnect saves partial text and closes the stream, 401/403/404/422/503/429 as JSON, two concurrent requests at the cap |
| `backend/tests/test_e2e_design.py` | end to end, edge | brief, materials, moodboard; consultant page limits; streamed reply (SSE body served by `page.route`): text appears and composer resets, error event and a stream without `done`, markup stays text, 429 keeps the typed text |
| `frontend/tests/design-logic.test.js` | unit, edge | brief, finishes, moodboard, uploads, message limits; `parseSse`: split frames at every cut, several frames per chunk, `\r\n` and `\r`, comments, malformed JSON, empty input, 200 000-character data |
| `frontend/tests/bricks-logic.test.js` | unit, edge | brick figure: count, palette, no overlap, grounded, seeded scatter, timeline at boundaries, negative, huge, NaN and infinite `t` |
| `frontend/tests/plan.test.js` | unit | plan functions: add, move, remove, undo, rooms from the wizard |
| `frontend/tests/studio.test.js` | unit, edge | dashboard metrics, activity sentences, project filter |

## Required after every change

End to end, regression (both full suites) and edge cases for the change (`CLAUDE.md`, step 5).

## Last result

2026-11-30, `dev` with the walking figure and the consultant stream (`9be3980`): backend 247 passed, 9 skipped
(`test_deployed.py` without a target), 2 failed (the two sign-up journeys, below). Run the suite alone: two runs at
the same time against one Supabase project delete each other's test users and fail with `supabase_auth` errors.

2026-11-30 (consultant streaming, branch `feature/consultant-streaming`): backend 239 passed, 9 skipped, **2 failed**
(the same two `test_e2e.py` journeys as below, failing before the change); frontend 53 passed. New: 31 tests in
`test_consultant_stream.py`, 5 browser tests in `test_e2e_design.py`, 10 `parseSse` tests. A manual check through
uvicorn showed frames arriving one by one and the upstream stream closed after a client disconnect.

Earlier, 2026-11-30 (Railway deployment, branch `dev`): backend 190 passed, 9 skipped (`test_deployed.py` without a
target), **2 failed**; frontend 31 passed. The two failures are `test_guest_builds_plan_registers_and_saves` and
`test_designer_opens_studio_invites_and_revises_client_plan` in `test_e2e.py`: they time out after sign-up. They
failed the same way before the change, most likely because email confirmation is on in the live Supabase project
([open-items.md](open-items.md)). Against the cloud: `test_deployed.py` 9 passed in dev and 9 passed in production
(`DEPLOY_ENV=production`); the browser journeys with `E2E_SITE_URL` on dev: 7 passed, the same 2 failed.

Earlier, 2026-11-23: backend 94 passed (incl. 3 browser journeys), frontend 31 passed. New files:
`backend/tests/test_design.py` (brief, finishes, uploads, moodboard, isolation, quota, suspended studio) and
`test_consultant.py` (fake OpenAI client: context, privacy, cap, failure, injection, tag escaping);
`frontend/tests/design-logic.test.js`. `backend/tests/test_e2e_design.py` (6 browser tests: client journey for brief, finishes and moodboard with
reload; designer sees the client's data; client-side rejections, markup stays text; stranger and signed-out
visitor; consultant page limits) passes together with `test_e2e.py` (9 browser tests in all). No chat message
reaches OpenAI in the suite; the real call was checked by hand once.

## Local setup notes

`backend/.env` needs `ALLOWED_ORIGINS` to include both `http://localhost:5500` and `http://127.0.0.1:5500` (the
journeys use the second). A system-level `OPENAI_API_KEY` overrides the one in `.env`; unset it before starting the backend.

## Not covered

Real touch devices (pinch zoom), browsers other than Chromium, screen readers, load, a studio with
many projects, a clean clone on another machine.

## Gotchas

- Every run of the backend suite deletes all `*@owndesign-test.example.com` accounts and their studios.
  Do not run it while someone is checking pages by hand with such accounts.
- Playwright matches accessible names by substring. A second link containing "Start designing" or a
  second heading containing the studio name breaks the journeys.
