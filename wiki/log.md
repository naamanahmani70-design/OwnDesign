# Log

Append-only. Newest at the bottom. Format: `## [YYYY-MM-DD] <type> | <title>`.

## [2026-11-19] plan | Phase 1 scope and approach approved
Read the PRD. The user chose: Phase 1 first, AI later through the OpenAI API, English-only UI, a new
cloud Supabase project. Plan approved: FastAPI + static frontend + Supabase with RLS.
Pages: [overview](overview.md), [decisions](decisions.md).

## [2026-11-19] infra | Supabase dev project created
New organisation `interior-design-platform` with project `interior-design-dev` (eu-central-1),
created with the Supabase CLI. Email confirmation switched off for development.
Pages: [architecture](architecture.md), [open-items](open-items.md).

## [2026-11-19] build | Phase 1 scaffold
Backend routes and geometry schemas, database schema with RLS, 2D plan editor, wizard and pages.
Commit `dd2cb52`. Pages: [architecture](architecture.md).

## [2026-11-19] design | UI aligned to the Stitch design system
The user asked mid-build to use the Stitch project "AI Interior Design Platform". Wizard and editor
follow its two matching screens; other pages follow its design system. Later-phase widgets left out.
Pages: [design](design.md).

## [2026-11-19] build | Dev Supabase wired, shared HTTP pool, E2E journeys, README
Integration tests against the real dev project, two browser journeys, run instructions.
Commit `c592463`. Pages: [testing](testing.md).

## [2026-11-19] security | Code review and security review, findings fixed
Independent code-review and security-review agents. No critical or high security finding. Fixed:
save-dialog bugs, keyboard placement, undo no-ops, vendored supabase-js with CSP, body-size cap for
chunked uploads, per-account quotas, one-owner unique index, suspended-studio writes, sequence grants.
Commit `f4ed029`. Pages: [security](security.md), [open-items](open-items.md).

## [2026-11-19] test | Phase 1 verified
Backend 41 passed (unit, integration, 2 browser E2E). Frontend 13 passed. Dev project left with no
test users or rows. Not tested: real touch devices, browsers other than Chromium.
Pages: [testing](testing.md).

## [2026-11-19] infra | GitHub repository created and made public
`main` and `dev` pushed to `github.com/JonathanZouari/OwnDesign`, default branch `main`. History
scanned for keys before pushing: none. Made public at the user's request.
Pages: [decisions](decisions.md).

## [2026-11-19] docs | CLAUDE.md and this wiki added
Working rules (plan first, Fable 5.2, E2E + regression + edge tests, security review at every stage,
commit per finished piece of code, subagents for specialist work) and the wiki seeded from Phase 1.
Model pinned in `.claude/settings.json`.
Pages: all.

## [2026-11-19] design | All Stitch screens pulled and compared with the app
The Stitch project had grown to eight screens; only two had been pulled. All eight (HTML and a
preview each) and two generated images are now in `design/stitch/`. Wizard and canvas were unchanged
in Stitch. The Stitch PRD document is a shortened copy of the repository PRD with nothing new.
Commit `c01e476`. Pages: [design](design.md).

## [2026-11-19] plan | Integrate the two Phase 1 screens, keep four as reference
Approved by the user: build the client portal and the studio dashboard now with real data only; keep
branding, dossier, AI consultant and renderings as design references until their phases.
Pages: [decisions](decisions.md), [open-items](open-items.md).

## [2026-11-19] build | Studio activity endpoint
`GET /v1/studios/{id}/audit`: latest 10 audit events, members only, read under RLS, metadata limited
to `version_no` and `author_role`. Test written first. Commit `faec162`.
Pages: [architecture](architecture.md).

## [2026-11-19] build | Client portal and studio dashboard rebuilt from Stitch
Built by the `ux-ui-designer` subagent. Portal: guest or account access, wizard or blank canvas,
invite greeting. Dashboard: metrics, project cards with plan thumbnails, search, invites, recent
activity. Code review (no critical or high) led to: a confirmation before a blank canvas replaces a
draft, previews loaded as cards come into view instead of for the first 12 only, invites shown from
the create response, and a fix for sidebar icons clipped by a descendant selector (wizard and editor
were affected too). Commit `173e359`. Pages: [design](design.md), [overview](overview.md).

## [2026-11-19] test | Portal and dashboard verified
Backend 43 passed, including 3 browser journeys; frontend 17 passed. New edge tests found a real
bug before commit: a long unbroken studio name widened the portal on a phone. Fixed in CSS.
Pages: [testing](testing.md).

## [2026-11-19] security | Review of the portal, dashboard and activity endpoint
`security-review` run on the three local commits before pushing. No finding. Checked: endpoint
authorization and RLS, response contents, plan geometry drawn as SVG in another user's browser,
text-only DOM building, the blank-canvas flow, the content security policy on both pages.
Noted, not fixed: audit event ids are sequential across studios.
Pages: [security](security.md), [open-items](open-items.md).

## [2026-11-19] docs | Workflow order corrected in CLAUDE.md
The `security-review` skill reviews local commits against `origin/main`, so the rule is now: commit,
review, then push. Pages: [security](security.md).

## [2026-11-23] build | Phase 2: brief, finishes, images, moodboard, AI consultant
Backend: three-plus migrations (tables, asset quota trigger, atomic consultant reservation), endpoints for
brief, finishes, assets, moodboard and consultant, tests first. Frontend: `design.html`, `consultant.html`
built by a general-purpose agent from the design system. Commits `90763ab`, `2c7278f`, `8a5bcc2`, `797dcec`,
`5466898`, `f50c0bb`. Pages: [overview](overview.md), [architecture](architecture.md), [decisions](decisions.md),
[design](design.md), [open-items](open-items.md).

## [2026-11-23] security | Review of the Phase 2 backend
Several findings fixed (suspended studios, upload race, consultant cap and context injection); see
[security](security.md).

## [2026-11-23] test | Phase 2 verified
Backend 94 passed, frontend 31 passed. Pages: [testing](testing.md).


## [2026-11-30] plan | Railway project with dev and production
Approved plan: one Railway project, environments `dev` (branch `dev`) and `production` (branch `main`), services
`frontend` and `backend`, Railway CLI. User decisions: one shared Supabase project, OpenAI key in both, `main` left
alone at first. Pages: [deployment](deployment.md), [decisions](decisions.md).

## [2026-11-30] security | Review of the deployment plan
Findings built into the brief: secrets never on a command line or in output, publishable-key-only check, PR
environments off, CSP and headers from Caddy, lean images, docs hidden in production. Pages: [security](security.md).

## [2026-11-30] build | Railway deployment files
Dockerfiles, Caddyfile, validated `config.js` generator, `railway.json` files, `ENVIRONMENT` setting with docs hidden in
production, `no-store` on API responses, forwarded headers trusted. Commits `930fa3b`, `198fbd3`, `936bc4f`,
`64c939d`, `bb03f08`, `b329f97`. Pages: [deployment](deployment.md), [architecture](architecture.md).

## [2026-11-30] security | Review of the deployment commits
No high or medium findings. Code review: Railway ignores `railway.json` inside a root directory (settings applied on
the services), forwarded headers (fixed in `b329f97`), low items recorded. Pages: [security](security.md), [open-items](open-items.md).

## [2026-11-30] infra | Railway project created and deployed
Project `OwnDesign`, four services and domains, variables set by name from `backend/.env` without printing values,
PR deploys off. `OPENAI_API_KEY` not set (empty locally). The GitHub app lacks repository access, so deploys were
triggered by hand. `main` fast-forwarded to `dev` (`b329f97`) on the user's request; production deployed. Supabase
auth push stopped: the live project differs from `config.toml` (confirmation on). Pages: [deployment](deployment.md), [open-items](open-items.md).

## [2026-11-30] test | Deployment verified
Backend 190 passed, 9 skipped, 2 failed (the same two journeys failed before the change); frontend 31 passed.
`test_deployed.py` 9/9 in dev and in production; browser journeys on cloud dev 7 passed, same 2 failed.
Pages: [testing](testing.md).

## [2026-11-30] build | Home page brick figure
Decorative 3D figure of generic studded bricks in the hero that comes apart and rebuilds in a loop (user request,
branch `feature/brick-figure`). three.js 0.180.0 vendored with checksums. Commits `0594912` to `de7633b`.
Frontend 43 passed; `test_e2e_home.py` 13 passed. The code review found no critical or high issues; the low items are in
[open-items](open-items.md). Pages: [design](design.md), [architecture](architecture.md), [testing](testing.md).

## [2026-11-30] build | Consultant streams its answer
New `POST /v1/projects/{id}/consultant/messages/stream` (server-sent events: `delta`, `done`, `error`); the checks
before the paid call are shared with the plain endpoint and still answer as JSON. Reply stored once (8000-character
cut), 30 s overall limit, generic error text, partial text stored on a browser disconnect, OpenAI stream always closed.
The page grows the answer bubble with `textContent` (`apiStream`, pure `parseSse`). Commits `6072dcd`, `f4aa9b6`,
`307a5cb`, `6781950`, `ebc3cab`; review fixes `75336f3`, `c085f8c`, `fc1f421` (deadline timer, own thread limit, cleanup on early cancel, audit failure; 35 stream tests). Backend 239 passed, 9 skipped, 2 failed (the two known `test_e2e.py` journeys);
frontend 53 passed. Pages: [architecture](architecture.md), [testing](testing.md).

## [2026-11-30] build | Consultant stream and walking figure on dev
Merged `feature/consultant-streaming` into `dev` (`bbd74fb`); the walking figure was fast-forwarded into `dev` before
(`fc6fa7a`). Reviews: streaming security review found nothing; the code review's six findings were fixed (deadline timer,
complete replies kept, a limit of 8 stream threads, stream closed on early cancel, audit failure still sends `done`, a
disconnect test). The walking figure review found low items only. On merged `dev`: frontend 61 passed, and the consultant,
stream, home, hardening and deploy-config tests 159 passed. Deployed to the dev environment. Through Railway the stream
answered 200 `text/event-stream`, the first words after 7.9 s, 64 deltas, ended with `done`. `OPENAI_API_KEY` was set
in both environments; the account needed credit first. Pages: [open-items](open-items.md).

## [2026-11-30] infra | Production updated to dev
`main` fast-forwarded to `dev` (`5e7ad2e`) on the user's request, bringing the walking figure and the streamed
consultant reply; both production services deployed by hand. `test_deployed.py` 9 passed with `DEPLOY_ENV=production`;
one streamed reply through production: 200, the first words after 9.7 s, 54 deltas, ended with `done`.

## [2026-11-30] docs | Consultant stream proposed to the project owner
Pull request #38 to the owner's `dev`: only the streamed consultant reply, rebuilt on top of the owner's `dev`
(branch `feature/consultant-stream-upstream`, the wiki text written for the owner's pages). It names the overlapping #21
and #5. #36 (brick figure against `main`, with deployment commits) was closed on the user's decision; the brick figure
is not proposed because the owner's landing page already has a walking marble figure.
