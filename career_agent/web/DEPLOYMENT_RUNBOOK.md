# RDS Career Atlas — Deployment Preparation Runbook (PROPOSAL ONLY)

Status: **planning document. No deployment has been authorized, configured, or performed.**
Every step below requires a separate explicit instruction from the participant in the
conversation where it is taken. Nothing here changes code, credentials, DNS, or any
cloud resource.

Deferred manual verification (carried from Task 12): exercising `/api/chat` and the six
structured workflows in a browser against the live private H200 endpoint has **not** been
done and is not claimed here. It is a prerequisite check before any deployment decision.

## 1. Current local architecture (as built and tested)

- Frontend: Next.js 15 + TypeScript, `career_agent/web/frontend`, dev/prod on `http://localhost:3000`.
- Backend: FastAPI, `career_agent/web/backend`, on `http://localhost:8000`, started with
  `python -m uvicorn app.main:app --port 8000` (loads the git-ignored `backend/.env`).
- Persistence: local SQLite only, at git-ignored `career_agent/web/backend/.runtime/career_agent.db`
  (override `CAREER_AGENT_DB_PATH`). No cloud database, storage, or hosted service is connected.
- Auth: real local Google OAuth (authorization-code + PKCE S256 + nonce), scopes
  `openid email profile` only, approved local redirect `http://localhost:8000/api/auth/google/callback`,
  hash-only rotating sessions in an HttpOnly / SameSite=Lax / Path=/ cookie (`Secure` enforced
  off-localhost). The mock sign-in seam exists only with `CAREER_AGENT_ENABLE_MOCK_AUTH=true`.
- Authorization: every `/api` route requires a session except the health probe, the OAuth
  handshake, and `GET /api/calendar/ics` (a pure render of the query string, kept public so a
  download link survives an expired session). The model routes refuse anonymous callers, so a
  public deployment cannot be used to spend provider budget. `tests/test_task24.py` enforces the
  inventory, the 401s, and cross-user isolation.
- Model inference: mock mode by default; live mode reads `MODEL_BASE_URL` / `MODEL_NAME` /
  `MODEL_API_KEY` server-side at request time only. No provider setting is ever sent to the
  browser (regression-tested with sentinel values in `tests/test_privacy.py`).
- Chat memory: inference APIs are stateless. The assistant rail (`/api/assistant/chat`, Task 21)
  sends only the active in-page conversation; the server assembles the trusted context from the
  caller's own records and returns it for disclosure through `/api/assistant/context`, and the
  legacy `/api/chat` passthrough carries at most the latest 20 user/assistant messages (24,000
  input characters) while rejecting browser-supplied system prompts. Both remember earlier turns
  within the active page only: a refresh or new browser session clears them because no transcript
  is persisted in SQLite.
- Resume handling: PDF/DOCX only, at most 10 MB, enforced while streaming by
  `POST /api/resume/upload` (Task 16). Raw bytes are parsed locally (pypdf; stdlib zip/XML for
  DOCX) in a generated temporary file deleted in a `finally` path, and raw text stays in request
  memory only — the database keeps just the structured draft, per-field provenance, and safe file
  metadata. `DELETE /api/profile/career` removes the metadata and draft; no resume content is used
  for training.

## 2. Host options (comparison only — no selection made)

| Option | Notes | Cost/card implications |
|---|---|---|
| Local machine (current) | Works today; single user; data stays on disk | None; not shareable |
| Hugging Face Spaces (Docker) | Card-free credits exist and were used for training jobs; fits the FastAPI+Next.js image | Check remaining HF credits; never add a payment method |
| Card-free PaaS alternatives | Any host must be usable without a card on file (project guardrail) | Bank card / UPI is out of scope; skip any host that requires one |
| Self-hosted VPS | Full control of domain/TLS | Requires a card-free provider; decision needed |

Constraint from the project spec: no bank card, debit card, or UPI anywhere; skip any provider
or execution path that requires a card on file.

### Temporary private model endpoint for local web verification

The lowest-change verification path is an authenticated Hugging Face Job with port 8000
exposed through the Jobs proxy. It mounts the existing private Stage 1.1 bucket directly,
so it does not create a second 51.6 GB model repository. The endpoint exists only while the
H200 job runs and is billed per minute plus the small exposed-port charge. The launcher has
a two-hour hard timeout and defaults to dry-run:

```bash
bash career_agent/deployment/hf_jobs/submit_stage1_1_inference.sh --dry-run
```

An authorized launch changes only `--dry-run` to `--launch` and requires `HF_TOKEN` to be
exported without printing it. The authenticated URL is
`https://<job-id>--8000.hf.jobs/v1`; the local backend uses it as `MODEL_BASE_URL`, uses
`career-agent-stage1-1` as `MODEL_NAME`, and sends the read-scoped token as `MODEL_API_KEY`.
Never use `--expose-public`: possession of the private URL alone must not grant inference.

## 3. Domain and OAuth redirect changes (when a host is chosen)

- Choose a domain/subdomain; point DNS at the chosen host.
- In Google Cloud Console, add the production redirect URI
  `https://<domain>/api/auth/google/callback` alongside the approved local one; the OAuth client
  secret stays server-side in the deployment's secret store (never in Git).
- Update the backend's allowed CORS origins from `http://localhost:3000` / `http://127.0.0.1:3000`
  to the production frontend origin (explicit list, credentials on).
- Update the frontend `NEXT_PUBLIC_API_URL` to the production backend URL.

## 4. HTTPS and cookie strategy

- Serve both apps behind HTTPS (host-provided TLS or a reverse proxy with Let's Encrypt).
- The session cookie is already `HttpOnly`, `SameSite=Lax`, `Path=/`, and the backend enforces
  `Secure` off-localhost; behind HTTPS this holds unchanged. Do not weaken it.
- Keep CSRF protections: state/nonce/PKCE on the OAuth flow, SameSite=Lax cookie, explicit origins.

## 5. Database

- Local SQLite is a development boundary, not a production database.
- Decision required: managed Postgres (or equivalent) on a card-free host, plus a migration path
  for the versioned schema in `app/db/migrations.py` and a backup schedule.

## 6. File storage

- No uploaded resume is retained after extraction: `POST /api/resume/upload` writes the bytes to a
  generated temporary file that is deleted in a `finally` path, and only the structured draft with
  per-field provenance and safe file metadata persist. Object storage is still not connected; if
  retaining originals is ever approved, it needs per-user scoping, size/MIME limits, a
  malware-scanning policy, and a retention/deletion rule. Decision required; out of scope until then.

## 7. Deletion and retention policy (current behavior, to be ratified)

- `DELETE /api/records/me` wipes all of the user's records (profile, targets, sources, roadmap,
  opportunities, events, applications, mail triage, social drafts, diagnostic attempts, resume
  metadata) and revokes the session; regression-tested in `tests/test_privacy.py` and
  `tests/test_diagnostics.py`.
- Raw resume content is never persisted: the temporary file is deleted after extraction, and only
  the structured draft, per-field provenance, and safe metadata survive (`DELETE /api/profile/career`
  removes them with the career profile).
- Decision required: retention window for inactive accounts and the exact deletion SLA.

## 8. Monitoring and error states

- `GET /api/health` returns `{status, mock}` only; provider config never leaves the server
  (sentinel-leak tested).
- Live model mode fails honestly: missing endpoint config → 502; malformed/ungrounded model
  output → 502; OAuth config missing → 503. No route returns mock data labelled live.
- Decision required: log aggregation/alerting target and uptime checks on a card-free host.

## 9. Rollback

- Deployments are git commits on the private branch; rollback = redeploy the previous commit and
  re-point DNS if needed. Keep `CAREER_AGENT_MOCK=true` as the documented safe mode for a
  degraded-but-honest state (the UI badge shows "Mock mode"; nothing is silently labelled live).
- Keep the private H200 endpoint independent of the web deployment so a web rollback does not
  disturb model serving, and vice versa.

## 10. Decisions still required from the participant (explicitly open)

1. Whether to deploy at all, and the target host (card-free constraint applies).
2. Domain and DNS ownership.
3. Production OAuth redirect URI approval in Google Cloud Console.
4. Production database provider and migration/backup plan.
5. File-storage policy if a retained original resume is ever approved.
6. Retention/deletion SLA for accounts and data.
7. Monitoring/alerting target.
8. Completion of the deferred live-H200-endpoint browser verification of `/api/chat` and the
   six structured workflows before any public-facing use.
