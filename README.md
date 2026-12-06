# recruitment-platform-api

FastAPI port of the NestJS backend (`recruitment-platform-be`), merged with the
YOLO detection service (`recruitment-platform-ai`) into **one codebase that runs
as two processes**:

| Process   | Entrypoint                                           | Port | Image                  |
|-----------|------------------------------------------------------|------|------------------------|
| API       | `uvicorn --factory app.main_api:create_app`          | 8080 | `Dockerfile.api`       |
| Detection | `uvicorn --factory app.main_detection:create_detection_app` | 8000 | `Dockerfile.detection` |

The detection process is kept separate so the API image never ships
torch/ultralytics, and a slow inference can never block API requests. The API
reaches it server-to-server (`AI_SERVICE_URL` + `AI_SERVICE_TOKEN`), as before.

The HTTP contract matches the NestJS API, so the frontend does not change:
`/api/v1` prefix, the `{success, message, code, data, metadata, timestamp}`
envelope, the same error codes and validation messages, the `access_token`
cookie, the same JWT claims, and 201 on POST.

## Status

Every module and route is ported. NestJS stays in production until the
switch-over.

| Done | Not ported (by decision) |
|------|--------------------------|
| foundation (config, logging, envelope/errors, guards, throttling, CQRS, DI, cron), auth, user, permission, mail, file-upload, company, category, skill, job, application, cv, bookmark, notification, job-alert, chat, interview, ai, detection | `monitoring` (see the differences below) |

The application module emits `job.applied`, `application.status_changed` and
`application.withdrawn` on the event bus; the notification module listens to the
first two, chat to the last two (a system line in the conversation), and the cv
module emits `cv.uploaded` for the `ai` module.

Realtime runs on python-socketio in the API process, on the same port:
`main_api.create_app()` wraps the FastAPI app in a `socketio.ASGIApp`
(`bootstrap.with_realtime`), so `/socket.io/` reaches the gateways and every
other path reaches FastAPI. Modules list their namespaces in
`Module(gateways=[...])` (`app/common/realtime/gateway.py`, the counterpart of
`@WebSocketGateway`); chat's `/ws` authenticates from the `access_token` cookie
of the handshake, as before. Presence and rooms are in-process, which holds for
the single-instance deployment.

Online interviews take place on Google Meet: the recruiter pastes the
meeting's link as `meetingLink`, and the API accepts only an
`https://meet.google.com/...` link (anything else is a 400
`INTERVIEW_MEETING_LINK_NOT_GOOGLE_MEET`). The API does not create the meeting
and streams no media. Interview sessions (`POST /interviews/:id/sessions`, end)
still record when an interview actually started and ended. Interview reminders
are emailed by a cron every 15 minutes: about 24 hours before the start, or
2 hours before for a short-notice booking, never for one booked within 2
hours of its start.

The `ai` module is the LLM features, through LangChain/LangGraph as in the
NestJS API: candidate matching (`POST /jobs/:id/matching-candidates`, an agent
with read-only tools scoped to the job's applicants), screening Q&A about one
candidate (`POST /jobs/:id/candidates/:candidateId/screening-questions`), skill
suggestions from the existing taxonomy (`POST /jobs/skill-suggestions`), job
drafts (`POST /jobs/draft`), and skill-based job recommendations for candidates
(`GET /job-recommendations`, no model call). Each uploaded CV is analyzed once
(the `cv.uploaded` listener, with an `analyze-pending-cvs` cron every 10 minutes
as the safety net) into the `cv_analyses` table that matching and
recommendations read. The AI routes share a tighter per-minute throttle.

Same variables as the NestJS API. Each capability picks its own provider and
model: `MATCHING_`, `CV_ANALYSIS_`, `SCREENING_`, `SKILL_SUGGESTION_` and
`JOB_DRAFT_` + `AI_PROVIDER` (`anthropic`, `openai` or `google`, default
`google`) and `AI_MODEL` (blank: the provider's default). The keys are
`ANTHROPIC_API_KEY`, `OPENAI_API_KEY` and `GOOGLE_API_KEY`; shared tuning is
`AI_TEMPERATURE` (0.2), `AI_REQUEST_TIMEOUT_MS` (30000, not applied to Google),
`AI_MAX_RESPONSE_TOKENS` (4096), `AI_MAX_CANDIDATES` (30),
`AI_ANALYSIS_BATCH_SIZE` (20), `AI_ANALYSIS_CLAIM_STALE_MINUTES` (5) and
`AI_THROTTLE_LIMIT` (10). A capability whose key is missing still boots; its
calls answer 503.

Storage (S3 or Supabase Storage through its S3 API) goes through boto3.
`POST /files/upload` (any signed-in user; multipart `file` + `folder`) takes
`avatars` and `company-logos` (images, returned as a public `url`) and
`chat-attachments` (images and PDF/DOC/DOCX, stored privately and returned as a
`key` the chat message carries and that is signed on read). The file's bytes
must match its declared type. The size limit is `GENERIC_UPLOAD_MAX_FILE_SIZE`
(default 5 MB; over it, 413).

The database schema is still owned by the **Prisma migrations in
`recruitment-platform-be`**. Run `npx prisma migrate deploy` and
`npm run db:seed` (RBAC roles/permissions; auth depends on them) from that
repo. This API only reads and writes the existing tables.

## Structure

Same Clean Architecture / DDD layout as the NestJS repo:

```
app/
├── main_api.py / main_detection.py   # process entrypoints
├── bootstrap.py                      # builds the API app (≈ bootstrap.ts + AppModule)
├── app_module.py                     # API_MODULES list (≈ AppModule.imports)
├── common/                           # config, cqrs, di, guards, filters, validators, …
└── modules/<name>/
    ├── domain/          # entities, value objects, repository interfaces, exceptions (no FastAPI/SQLAlchemy)
    ├── application/     # Command/Query + handler pairs, DTOs, mappers, ports, cron jobs
    ├── infrastructure/  # SQLAlchemy repositories, mappers, adapters implementing ports
    ├── presentation/    # controllers, request DTOs
    └── <name>_module.py # providers, handlers, controllers, cron jobs of the module
```

Mapping of the NestJS building blocks:

| NestJS | Here |
|--------|------|
| `@Injectable` + constructor injection | `app/common/di/container.py`: autowired from `__init__` type hints |
| `@nestjs/cqrs` `CommandBus`/`QueryBus` | `app/common/cqrs/bus.py`: `@command_handler` / `@query_handler` |
| `@Controller` + `@UseGuards` + `@RequirePermissions` | `Controller(...)` routes with `public=`, `permissions=`, `throttle=` |
| class-validator DTOs | pydantic models + `app/common/validators/rules.py` (same messages and order) |
| Prisma | SQLAlchemy 2 async (asyncpg); one session per repository call |
| `@nestjs/schedule` | APScheduler in the API process (single worker): hourly job expiry, the 07:00 job-alert digest, interview reminders every 15 minutes, pending CV analysis every 10 minutes |
| `EventEmitter2` | `app/common/events/event_bus.py` |
| `@WebSocketGateway` + `@SubscribeMessage` | `app/common/realtime/gateway.py`: `Gateway` + `@subscribe` (python-socketio) |

## Development

Requires [uv](https://docs.astral.sh/uv/) and Python 3.12 or 3.13.

```bash
cp .env.example .env                  # fill in the secrets
docker compose up -d postgres redis localstack
uv sync                               # API dependencies + dev tools
uv run uvicorn --factory app.main_api:create_app --reload --port 8080
```

Swagger UI is at `http://localhost:8080/api/v1/docs` (JSON at `/api/v1/docs-json`).

Detection process (pulls torch/ultralytics, CPU build on Linux):

```bash
uv sync --extra detection
uv run uvicorn --factory app.main_detection:create_detection_app --port 8000
```

Both processes in containers: `docker compose --profile app up -d --build`.

## Tests and lint

```bash
uv sync --group detection-test        # OpenCV/numpy for the detection tests (no torch)
uv run pytest                         # unit + API contract + detection tests
RUN_MODEL_TESTS=1 uv run pytest tests/detection/test_model_smoke.py   # real YOLO weights
uv run ruff format app tests && uv run ruff check app tests
```

- `tests/unit/`: domain and handler tests with mocked ports (ported from the NestJS specs).
- `tests/api/`: the whole app through `TestClient`, with repositories replaced via
  `app.state.container.override(...)`. No database or Redis needed.
- `tests/detection/`: the detection service's original tests, against a fake detector.

Integration against a real Postgres/Redis (the NestJS `test:e2e` equivalent) is
not set up yet.

## Deliberate differences from the NestJS API

Bug fixes made while porting. Each one changes a response the NestJS API returned:

- `PATCH /jobs/:id` no longer resets `employmentType`/`workMode`/`currency` to the
  create defaults when they are left out (the `PartialType(CreateJobDto)` bug).
- A job's `requirements`/`benefits`/`workingHours` sent as `null` become `[]`;
  NestJS returned a Prisma 500 for this.
- `POST /auth/change-password` on a social-only account (no password) returns
  403 `AUTH_INVALID_OLD_PASSWORD` instead of 500.
- OAuth callback: `state` is checked before the code exchange, and a provider
  failure redirects with `?error=OAUTH_FAILED` instead of a 500 JSON response.
- `PATCH /categories/:id` and `PATCH /skills/:id` with `"name": null` leave the
  name unchanged; NestJS passed the null to Prisma and returned a 500.
- Facebook `fullName` is built from first/middle/last name.
- `birthDate` also accepts a date-only value (`YYYY-MM-DD`, read as UTC midnight).
- The throttler fails open (allows the request) when Redis is unreachable.
- Query-string validation errors (`page`, `limit`, search filters) use
  pydantic wording; body validation keeps the class-validator codes.
- Detection: an unsupported media type returns 415 even when no model is loaded.
- CV analysis records the model that actually ran (`CV_ANALYSIS_AI_MODEL`, or
  the provider's default) in `cv_analyses.model`. NestJS recorded an
  undeclared `AI_MODEL` setting (default `claude-sonnet-5`), even on Gemini.
- A screening answer whose content comes back as a list of blocks is read as
  its joined text instead of failing as an empty answer.

Changed by decision, not ported from the NestJS API:

- Interviews: the in-platform video room is gone (`useRoom`, the `/rtc`
  namespace, `POST /interviews/:id/room/join`, and the `STUN_URLS`/`TURN_*`/
  `ROOM_PROVIDER` variables). An online interview is a Google Meet link, and
  `meetingLink` must be one when it is set on create or reschedule. Stored
  interviews with another link, or that used the room, still load; their
  `useRoom` column stays in the schema but is no longer read or written.
- The `monitoring` module (`/monitor` namespace, AI monitoring of the video
  room) is not ported: without the room there is nothing to monitor. The
  session's `monitoringConsentAt` is no longer returned.
