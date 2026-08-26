# Junction Data Consistency Layer

A backend service that solves a real, documented data-integrity problem for [Junction](https://www.junction.com) (formerly Vital) — a unified health data API that aggregates data from wearables like Apple Watch, Oura, Garmin, and Fitbit.

## The Problem

Junction's own documentation states that customers are expected to handle deduplication and out-of-order event delivery themselves — Junction does not guarantee events arrive once, or in order.

Sleep data specifically is not a one-time event. A wearable typically sends **two updates for the same sleep period**:

1. A `tentative` summary shortly after the user wakes up (an initial, less accurate prediction)
2. A `confirmed` (or provider-specific equivalent, e.g. `completed`) summary hours later, once the provider's backend has run a more accurate analysis

A naive ingestion system will do one of two things wrong:
- **Duplicate rows** — every retry or re-delivery creates a new record
- **Data corruption** — a late-arriving stale `tentative` packet overwrites a correct `confirmed` one, or vice versa, depending on network timing

This project is the reference implementation of the solution Junction's docs describe but leave to each customer to build.

## Architecture

```
Wearable Device (Oura / Garmin / Apple Health)
            │
            ▼
      Junction API (aggregates + normalizes)
            │
            ▼  (webhook, Svix-signed)
┌─────────────────────────────────────────┐
│       Route Layer (FastAPI)             │  ← receives webhook, verifies signature
├─────────────────────────────────────────┤
│       Schema Layer (Pydantic)           │  ← validates + normalizes payload shape
├─────────────────────────────────────────┤
│       Controller Layer                  │  ← owns transaction boundary
├─────────────────────────────────────────┤
│       Service Layer                     │  ← business logic: resolve ordering signal
├─────────────────────────────────────────┤
│       Repository Layer (SQLAlchemy)     │  ← atomic PostgreSQL UPSERT
└─────────────────────────────────────────┘
            │
            ▼
   PostgreSQL (sleep_summaries table)
   UNIQUE(user_id, calendar_date, provider)
```

### How a single day's row actually evolves

```
 t=0        Wearable syncs, Junction fires webhook #1
            ┌───────────────────────────────┐
            │ tentative   score=70  08:00   │  → INSERT (no row existed)
            └───────────────────────────────┘

 t=1        Junction retries the SAME event (network hiccup)
            ┌───────────────────────────────┐
            │ tentative   score=70  08:00   │  → ON CONFLICT: identical, no-op
            └───────────────────────────────┘

 t=2        A stale, out-of-order packet arrives late
            ┌───────────────────────────────┐
            │ tentative   score=65  07:40   │  → older than stored row, no-op
            └───────────────────────────────┘

 t=3        Provider finishes real analysis, sends confirmed summary
            ┌───────────────────────────────┐
            │ confirmed   score=88  08:00*  │  → state upgrade: ALWAYS replaces,
            └───────────────────────────────┘     even if timestamp is older than
                                                    the tentative row's timestamp

 Final DB state for (user_id, 2026-08-18, garmin):
 ┌───────────────────────────────┐
 │ confirmed   score=88          │   ← exactly one row, correct data
 └───────────────────────────────┘
```

## How Deduplication Works

A single **compound unique constraint** — `(user_id, calendar_date, provider)` — combined with a **conditional PostgreSQL upsert** (`ON CONFLICT ... DO UPDATE ... WHERE`) does all the work atomically, at the database level:

| Incoming event | Existing row | Result |
|---|---|---|
| Duplicate (identical) | Exists | Ignored — no-op |
| Older data, arrives late | Newer row already stored | Ignored — no-op |
| Genuinely newer data | Older row already stored | Row is replaced |
| `confirmed` | Existing row is `tentative` | Always replaced — state upgrade always wins, regardless of timestamp |
| `confirmed` | Existing row is also `confirmed` | Replaced only if genuinely newer |

This guarantees **exactly one row per user, per day, per provider** — no matter how many times Junction retries delivery or how out-of-order the network delivers events.

## Security

The webhook endpoint is public, so it verifies every request using **Svix-standard HMAC-SHA256 signature verification**:

- Signed content is built as `{msg_id}.{timestamp}.{raw_request_body}`
- Verification uses `hmac.compare_digest` (constant-time comparison, prevents timing attacks)
- Verification runs against the **raw request bytes**, before Pydantic parses the body
- Requests with a missing or invalid signature are rejected with `401 Unauthorized`

Manually tested against a deliberately forged signature (rejected with `401` and a clear error message) and a signature computed from scratch with a standalone script against the real webhook secret (accepted with `200`, payload processed).

## Real-World Finding: Documentation Drift

Junction's public API docs describe `updated_at` as a top-level field. Live webhook payloads received during testing placed timing information differently, and did not always include `updated_at` at all — some events only included `created_at`, which the docs separately mark as deprecated.

The service handles this by falling back through `updated_at` → `created_at` → `bedtime_stop` → server receipt time, and treats state transitions (`tentative` → `confirmed`) as authoritative regardless of timestamp reliability, since a deprecated field cannot be trusted as an ordering signal on its own.

## Tested Scenarios

All automated via `pytest`, run against real PostgreSQL, not mocks:

- Duplicate event is ignored
- Late-arriving older data is rejected
- Genuinely newer data replaces the old row
- `confirmed` always upgrades over `tentative`, even when its timestamp is older — the one edge case where naive "keep the newest timestamp" logic would get it wrong
- Signature verification (manually tested): a valid, self-computed signature is accepted; a forged signature is rejected

```
tests/test_sleep_repository.py::test_duplicate_event_is_ignored PASSED
tests/test_sleep_repository.py::test_late_older_data_is_rejected PASSED
tests/test_sleep_repository.py::test_genuinely_newer_data_replaces_old PASSED
tests/test_sleep_repository.py::test_confirmed_always_upgrades_even_with_older_timestamp PASSED
```

## What Was Deliberately Not Built

- **Message queue (Redis/RabbitMQ)** — At this scale, the atomic `ON CONFLICT` query on PostgreSQL already provides the concurrency guarantee a queue would otherwise be needed for. Adding one now would be unnecessary complexity for the current scope.
- **Signature timestamp expiry (replay protection)** — Standard practice rejects requests with a `svix-timestamp` older than 5 minutes. This was intentionally left out during development to allow replaying real historical webhook payloads for debugging.

## Tech Stack

FastAPI · PostgreSQL · SQLAlchemy (async) · Pydantic · pytest · Svix webhook signature verification

## Local Setup

```bash
git clone <your-repo-url>
cd junction_api
pip install -r requirements.txt
# set DATABASE_URL and JUNCTION_WEBHOOK_SECRET in .env
python -m core.create_tables
uvicorn main:app --reload
pytest -v
```

## License

MIT — see `LICENSE`.