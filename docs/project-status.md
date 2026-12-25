# Haunted Halls — Project Status

**Last synchronized (planning memory sync):** September 8, 2026
**Engine baseline:** `haunted-halls-engine` `main` at commit `70081498aaec87895969865333ea574eba4cd654`
**Web baseline:** `haunted-halls` `main` at commit `b836691839185ad9b115eda530fbe00df2411ebf`

Synchronization metadata is planning memory, not an implementation version:
ordinary code, documentation, and Copilot changes do not update these fields.
They are updated together only during an explicit synchronization pass.

## Project goal

Haunted Halls is a long-running AI-driven MUD/chat game and learning project
focused on reliable agentic AI architecture. Models interpret player intent,
synthesize memory, and narrate; deterministic game rules and authoritative
state increasingly remain outside model control.

## Current architecture

The public Next.js application/BFF authenticates requests and calls the private
FastAPI engine with trusted user context. The engine owns campaign ownership,
game state, deterministic rules, persistence, orchestration, model guardrails,
memory, and narration.

Normal turn flow is:

```text
player text -> Action Parser -> ToolExecutor -> Story/rule progression
  -> authored progression rewards -> Director -> WorldAuthorityExecutor
  -> Narrator grounded in final authoritative state
```

Stable cross-repository authority and security invariants belong in
[architecture.md](architecture.md). Haunted Halls-specific Claude review requirements belong in
[../.claude/dev-loop-policy.md](../.claude/dev-loop-policy.md), while generic loop mechanics are provided by the external `jt-dev-loop` plugin. The broader roadmap is
[issue #52](https://github.com/jtesolin/haunted-halls-engine/issues/52).

## Completed phases

- **Phase 1:** FastAPI campaign/chat foundation, persistent campaigns and
  conversations, and the Next.js player experience.
- **Phase 2:** Model-backed narration with centralized model policy, usage
  accounting, token budgets, and request/model guardrails.
- **Phase 3:** PostgreSQL-compatible persistence, explicit Alembic deployment
  migrations, and deployed Cloud Run/Cloud SQL infrastructure with automated
  delivery foundations.
- **Phase 4:** Campaign-scoped recent-turn, summary, semantic, and reflection
  memory behind dedicated agents and services. Semantic retrieval remains a
  deliberately lightweight implementation rather than a vector database.
- **Phase 5:** A structured agentic pipeline separates natural-language action
  parsing, typed player intent, deterministic tool/rule execution, and
  grounded narration, with local/MCP tool-registry support.
- **Phase 6:** Authoritative deterministic world state, player tools, scene
  projections, ownership boundaries, and narrator grounding.
- **Phase 7:** A separate deterministic world-authority boundary and
  model-backed Director proposal pipeline, with privileged actions executed
  only through `WorldAuthorityExecutor`.
- **Phase 8A–8C:** Authored story definitions and deterministic quest
  progression, bounded character progression, and deterministic ability
  availability/check domain foundations.
- **Phase 8D:** Story progression was integrated into normal turns before
  Director context; Director gained bounded story/character context and
  authored narrative actions without direct state-mutation authority.
- **Phase 8E:** Provider-free AI evaluation harness foundation.
- **Phase 8F1:** Authored quest-completion rewards. The completed Library's
  Whisper quest grants +2 investigation and unlocks `keen_eye`; a persistent
  campaign-state claim prevents duplicate grants, and only a narrow
  authoritative effect is exposed to the Narrator.
- **Phase 8F2:** New campaigns receive two validated AI-generated, persisted
  starter abilities, represented with a bounded engine-owned mechanical
  vocabulary. Generated ability meaning shown to players is derived
  deterministically from that vocabulary, not from arbitrary generated
  description prose. Narrator ability-use inputs preserve authoritative
  ownership, availability, and resolved outcomes while presenting only
  player-safe, in-world results. `keen_eye` is the first player-invokable
  deterministic gameplay check, with an authored Library inspection at
  difficulty 2.
- **Phase 8F3:** New generated starters use thematic names and can use bounded
  deterministic presence/supernatural-presence sensing, portable-item pull,
  open/close toggles, or light/extinguish toggles. Mechanical meaning remains
  engine-owned and deterministic. Existing generic Phase 8F2 definitions remain
  valid and are neither rewritten nor assigned guessed mechanics. Both parser
  paths enforce unique explicit available-ability references and player-supplied
  object targets before execution; references shared with accessible items require
  an explicit ability qualifier, using the same canonical identifier semantics
  as item resolution. New starter references cannot collide, and
  generated opening fails closed on any present lock state except literal `False`.
  Runtime parsing rejects canonical legacy reference ambiguity without rewriting
  definitions; presence outcomes retain the searched room scope for narration.
  Provider targets are compared canonically but replaced by player-supplied text;
  item collision checks share the resolver's ID/name/alias/tag vocabulary.
  New starters reject canonical built-in invocation collisions; runtime explicit
  references use the same bounded canonical semantics without rewriting legacy names.
  Successful typed generated retrievals emit the existing item-acquisition story
  signal, preserving same-turn quest completion and authored reward processing.
- **Starter provider contract hardening:** Provider-facing generation uses
  bounded operation choices (originally separate sensory and utility slots);
  deterministic conversion builds the engine-owned mechanics, leaving persisted
  definitions and existing campaigns unchanged. CI exercises the real OpenAI
  Structured Outputs SDK boundary with mocked HTTP and no network or token spend.
- **Phase 8F4:** Generated levitation, spider climb, supernatural jump, and
  water walking perform one deterministic authored-route crossing to a stable
  landing through the player ToolExecutor. Local route/destination grounding,
  persisted movement, room-entry progression, final-scene narration, rollback,
  and replay use normal turns. New campaigns choose exactly two mechanically
  distinct starters from the combined sensing/object/traversal pool; legacy
  8F2/8F3 saves are not regenerated, rewritten, or backfilled. Rain Court offers
  a reachable demonstration with ordinary alternatives. See
  [traversal.md](traversal.md) for constraints, coverage, and staging checks.
  Follow-up fix: a grounded owned traversal invocation with a missing or
  unsupported destination (e.g. "touch the ceiling") is now a typed, narrated,
  non-moving failure instead of HTTP 422; ungrounded/model-invented targets
  remain invalid.

## Persistent campaign scenarios (issue #121)

New campaigns persist a compact scenario (premise, objective, stakes, hidden
truth, optional clue beats, possible outcomes) in campaign state under
`scenario`, generated by the existing starter-ability structured call (no extra
model call) with a deterministic fallback; legacy campaigns lazily receive the
fallback on their next successful turn. The Narrator receives a bounded story
context each turn and reports discovered beats or a terminal outcome with a
trailing `[[STORY ...]]` marker that is always stripped and persisted only
with the turn's atomic write. A concluded story keeps a persisted outcome and
play continues as an epilogue; it is distinct from campaign deletion. See the
state-ownership/seam notes in [architecture.md](architecture.md). No Story
Director agent, extra per-turn model call, API field, or frontend change.

Issue #123: the creation opening is grounded in the scenario's player-known
objective and stakes (Narrator directive plus a deterministic backstop that
appends whichever the opening omits, no extra model call), and the campaign
title is a one-time, scenario-grounded generation. Issue #125: scenarios gain an optional player-known `opening_hook`; the opening
is built around it and the backstop now inserts the in-world hook instead of a
"Your purpose:" suffix (see architecture.md). Staging must verify narrative
coherence, not word overlap. Scenario fallback is logged
as `campaign_scenario_fallback` with reason `missing|invalid` and no story
content. Objective actionability is prompt-enforced, not validated.

## Exploration graph and API (issue #128)

Campaigns persist a player-discovered exploration graph in campaign state and
expose it read-only at `GET /api/campaign/{campaign_id}/exploration` (current
location, discovered nodes/edges with anonymous frontier nodes, flat current-room
observations). No migration, extra model call, or frontend change; see
[architecture.md](architecture.md). Frontend visualization is a separate issue.

## Journal room notes (issue #132)

The exploration journal persists last-known notes for every visited room, with
deterministic cross-room NPC/item corrections, and exposes
`GET /api/campaign/{campaign_id}/exploration/rooms/{room_id}` (404 for
undiscovered rooms). Frontend room selection is haunted-halls#96. See
[architecture.md](architecture.md).

## Current Phase 8 status

**8F4 is implemented; Phase 8 and #52 remain open.** `keen_eye` remains the
authored deterministic Library check at difficulty 2. Crafting/alchemy is
explicitly deferred to a later phase, not part of this traversal slice.

The engine character-detail API (`GET /api/character/{character_id}`,
[#108](https://github.com/jtesolin/haunted-halls-engine/issues/108)) now
exposes the character's persisted inventory and owned built-in/generated
abilities with player-facing mechanical summaries as a read-only projection.
Frontend presentation/UI of those character details remains out of scope for
this engine slice.

The authenticated campaign detail and list responses
(`GET /api/campaign/{campaign_id}`, `GET /api/campaigns`,
[#111](https://github.com/jtesolin/haunted-halls-engine/issues/111)) now expose
a nullable `character_id` read from the persisted campaign-to-character
association, so the frontend can identify the campaign's character and call the
character-detail API. It is `null` only when no character row exists; if several
exist, the earliest-created one is returned deterministically. Owner scoping and
other campaign fields are unchanged. See the contract in
[architecture.md](architecture.md).

Engine [#114](https://github.com/jtesolin/haunted-halls-engine/issues/114):
new campaigns (`POST /api/campaign` and auto-created chat campaigns) now persist
a starter character atomically with the campaign, so `character_id` is non-null
end-to-end and `POST /api/campaign` returns it. The name is generated with the Faker
library at creation (product decision, no player-name source exists; backfilled
campaigns get a generated name too); inventory and abilities
remain projected from persisted campaign state. Migration
`0005_backfill_characters` idempotently repairs existing campaigns that had no
character, and aborts with a clear error (changing nothing) if a deterministic
character ID collision would prevent a repair. Frontend preview smoke testing remains a manual follow-up.

## Runtime provider and Action Parser contract

Application startup requires configured OpenAI provider access. Model-backed
agents interpret natural-language intent; deterministic validation grounds
interpreted ability IDs and targets against player text and authoritative
context instead of requiring a second regex command grammar. Missing provider
configuration and provider failures do not select fallback gameplay. Tests
remain provider-free through explicit doubles and mocked SDK HTTP transport.
Ability grounding selects a unique concrete reference occurrence, applying item/route
namespace qualification to that occurrence and pairing it with a non-overlapping
player-supplied target rather than conflating invocation and target vocabulary.

## Daily usage testing budget

Issue #101 raises the defaults to 300,000 counted model tokens and 100 player
requests per user per UTC day, and 1,000,000 counted model tokens per environment
per UTC day. Project requests remain capped at 1,000/day and campaigns at 20 turns.
UTC reset semantics and quota error contracts are unchanged. Issue #117 changed
the accounting units (logical requests in a durable ledger, reservation-based hard
token caps; see architecture.md); project requests now count logical requests, so
the 1,000/day project request cap allows roughly three times as many turns as
before at the same value, with the 1,000,000 token cap as the binding backstop.

No quota overrides were found in the deployed production/staging Cloud Run
services or canonical deployment workflows and Terraform in `jtesolin/haunted-halls`.
Preview Terraform also uses the defaults; no preview services were deployed when
checked. The limits become effective with the updated engine image deployment
and production promotion. Isolated preview databases retain separate project
counters; this is not an aggregate preview-wide or hard dollar budget.
Quota-accounting redesign (#102) remains a separate follow-up. Campaign title
generation (#103) now uses a dedicated `CampaignTitleGenerator` agent (`gpt-6-luna`,
reasoning effort `none`, 64-token output cap, premise, objective and opening text (#123; set once at creation) instead of a second
full Narrator call; it is reserved/finalized per call like every other model call
and recorded under its own `CampaignTitleGenerator` agent name.

All model-backed operations moved to `gpt-6-luna` (#134): OpenAI shut down
`gpt-5-nano` on 2026-12-11 and scheduled `gpt-5.4-nano` for shutdown on
2027-04-01. See the README for efforts, rates and cost estimation. Token limits
and output caps are unchanged. Recurring model compatibility checks (#135) remain
a follow-up.

## Preview environment status

- **Shared preview foundation is implemented and live-verified**
  ([jtesolin/haunted-halls#40](https://github.com/jtesolin/haunted-halls/issues/40)):
  dedicated preview project/security boundary, isolated foundation/per-PR
  Terraform state, exact-workflow-ref WIF, and a hardened preview DB/provisioner
  path on shared Cloud SQL. Direct Cloud Run IAP bootstrap is proven, the
  preview-only OpenAI secret is populated, and the final live-backed Terraform
  plan has no planned changes.
- **Remaining automatic per-PR lifecycle work:**
  [jtesolin/haunted-halls#41](https://github.com/jtesolin/haunted-halls/issues/41)
  for frontend PR previews; then
  [jtesolin/haunted-halls-engine#85](https://github.com/jtesolin/haunted-halls-engine/issues/85)
  for engine PR previews after frontend previews are proven end-to-end.
  Neither follow-up is complete.

## Stable invariants and explicit deferrals

- Story completion, progression rewards, ability ownership, checks, and world
  actions are deterministic authoritative operations.
- Authored reward definitions are static; reward claims are persisted in
  campaign state without a database migration. Models may observe and narrate
  an earned reward but never grant one.
- The engine enforces internal authentication, trusted user resolution,
  campaign ownership, transaction rollback, and explicit migration execution.
  Chat auto-creation (missing or empty campaign ID) inserts a campaign once;
  existing-campaign turns and completed idempotent replays do not attempt
  another campaign insert.
- D7A's observability foundation (OpenTelemetry tracing) is implemented;
  remaining D7 slices and production observability activation beyond D7A,
  generic reward/achievement/rules DSLs, combat progression, levels/classes,
  model-selected rewards, frontend progression UI, and broad evaluation
  expansion remain deferred.
- New generated ability effects execute from authoritative state without
  Director, WorldAuthorityExecutor, or model adjudication.

See [architecture.md](architecture.md) for durable architecture decisions and
the repository instructions for implementation boundaries.
