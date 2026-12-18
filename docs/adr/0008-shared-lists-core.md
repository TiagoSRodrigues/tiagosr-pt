# 0008. Shared lists core

Status: accepted (Phase 2b)

## Context

Movies, restaurants and notes are all lists that people share and suggest items to. The
review triage chose membership items (`USER#<id>` / `LIST#<id>`) over scanning, plus
idempotent creates, conditional writes, paging and per-person limits.

## Decision

- One reusable core (`portal.core.lists`, `suggestions`, `lists_api`). An app supplies its
  table and the pydantic model of one entry, and gets the same routes: lists, members,
  entries, suggestions.
- Each app has its own table with generic `pk`/`sk` keys and a TTL attribute `expiresAt`
  (`DataStack.app_table`). Lists, members, entries, memberships and suggestions share it;
  "my lists" is one query on `USER#<id>`, no index.
- Roles on a list: one `owner`, `editor`, `viewer`. The portal admin may read any list but
  not change other people's. Guests read only lists the admin marks as demo.
- Sharing and suggestions go only to registered, active, non-guest people.
- Counters (`memberCount`, `entryCount`) change inside the same transaction as the item,
  with caps (20 members, 2,000 entries, 100 lists per person). Lists and entries carry a
  `version`; a stale update gets 409.
- Creates accept an `Idempotency-Key` header (kept a day). Daily limits per person: 50
  lists, 500 entries, 50 suggestions, 100 uploads.
- Cursors are opaque and bound to the partition they came from.
- Files: presigned S3 POSTs that S3 enforces (type, size, the uploader's own folder), short
  presigned GETs, both with `expiresAt`. Images and PDF only; no SVG (it can carry scripts).

## Consequences

- A new list app is a router of a few lines plus a table and a function in the stacks.
- Deleting a list is not one transaction; it removes children first and the list last, so
  an interrupted delete can be repeated.
- Local development signs upload URLs but has no S3 behind them; tests use moto.
