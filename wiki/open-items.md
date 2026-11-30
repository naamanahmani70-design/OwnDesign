# Open items

Remove an item when it is resolved and note the resolution in [log.md](log.md).

## Needs a product decision

- **Deleting a client account** also deletes their projects, including versions a designer saved. The PRD leaves retention open.
- **Invites** never expire and are not bound to the invited email address.
- **Product name.** "ATELIER" comes from Stitch; the PRD says undecided.
- **PRD text** still says "no paid API", which the OpenAI decision overrides.

## Phase 2 gaps

- **Consultant retention and consent.** Conversations are kept without an expiry or a delete action; the brief and plan text go to OpenAI. A privacy notice and a retention rule are needed before production.
- **Spend and storage budgets.** The message cap is per user only; there is no per-studio or global ceiling, no per-studio storage quota (20 projects x 30 images x 5 MB per account), and nothing limits studios per user beyond one owned studio.
- **Thread pool.** The consultant call is synchronous and holds a worker for up to 30 s; many parallel requests could starve other routes. Move to an async client and an in-flight limit.
- **Orphaned image files.** Files of a deleted project or user are queued in `storage_deletions` and removed only the next time an asset is deleted. Needs a scheduled drain.
- **Delete-then-insert saves** of finishes and the moodboard are not atomic.
- **Studio dashboard** does not link project cards to the brief, finishes or moodboard; designers reach them through the editor.
- The editor has no link to the Phase 2 pages at 767 px and below.

## Later phases with a Stitch screen waiting

Studio branding, project dossier and export, 3D renderings: designs are in
`design/stitch/` ([design.md](design.md)). Each is built as a real feature in its own phase.

## Before production

- **Supabase auth settings are out of sync** (found 2026-11-30): the live project has email confirmation on,
  no redirect URLs, minimum password 6 and a localhost `site_url`; `supabase/config.toml` says confirmation off,
  password 8. Decide whether confirmation stays on, then add the Railway frontends' `/auth.html` to the redirect
  list ([deployment.md](deployment.md)). Probably the cause of the two failing browser journeys ([testing.md](testing.md)).
  Confirmation on also needs custom SMTP: the built-in mailer is heavily rate limited.
- **One Supabase project for dev and production** (user decision). Dev runs untested code with the same service key,
  so production must hold no real customer data until a separate project exists; rotate the secret key at the split.
- **Railway GitHub app has no access to the repository**, so pushes do not deploy ([deployment.md](deployment.md)).
- `OPENAI_API_KEY` is not set on Railway (empty locally), so the consultant answers 503 in the cloud. Consider a
  separate key with its own spend limit per environment.
- `ENVIRONMENT` defaults to `development`; a production service without it would serve `/docs`. Consider failing closed.
- Unhandled 500 responses do not get the `no-store` header (the error handler sits outside the middleware).
- The entrypoint tests run with Git Bash's grep locally, not Alpine's busybox; run them inside the image in CI.
- HSTS has no `includeSubDomains`.
- Rate limiting on the API.
- Sign-out does not invalidate an already issued token before it expires.

## Smaller

- **Walking brick figure** (review, 2026-11-30): the shadow is clipped at about 700 px wide in the stacked layout; the
  figure jumps to a new spot when the window is resized mid-walk; `test_reassembled_figure_is_back_in_one_piece`
  compares two gait phases and may be flaky. The four fake-clock walk tests fail against a remote site
  (`E2E_SITE_URL`) although the figure runs there with no errors; they pass locally.
- **Consultant stream:** the first words take about 8 s (the model reasons first); the composer shows the status
  meanwhile. No test covers the "reply complete just before the deadline" path.
- **Brick figure** (code review, 2026-11-30):
  - The reserved figure box disappears when WebGL is missing, which shifts the layout.
  - The headline is cramped from 768 to about 900 px.

- Below 1200 px the sidebar is hidden, so the dashboard's in-page section links are not reachable there.
- The wizard replaces an unsaved draft after a notice only; the portal's blank canvas asks first.
- The dashboard lists every project of the studio on one page; there is no paging yet.
- The dashboard's "no match" message is shown by un-hiding it, which some screen readers announce unreliably.
- `.area`, `.version` and `.wide` are global classes in `app.css` and are easy to collide with.
- Audit event ids are one sequence across all studios, so a member can infer overall event volume.
- Fonts load from Google, which exposes the visitor's IP address to Google.
- The editor's sign in/out button is hidden on phones.
- The coordinate limit is enforced in the editor only by clamping the view.
- Two adjacent rooms from the wizard produce two overlapping walls.
- Commit author address in the published history is the user's personal one (published by the user's choice).
