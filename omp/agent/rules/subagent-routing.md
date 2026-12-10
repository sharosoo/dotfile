---
description: >-
  Every subagent spawn names a model agent chosen by skill://model-routing; never default to
  the orchestrator's own model family.
alwaysApply: true
---

# Subagent routing

- Before the first `task`/`agent()` spawn in a session, read `skill://agent-orchestration` and `skill://model-routing`, and run `~/.omp/agent/managed-skills/model-routing/headroom.sh`. Re-run it before each later spawn wave and keep concurrent subagents per model family within its `SUBAGENT BUDGET` lines (set by the account-rotation service from quota state and the number of working omp sessions).
- **Language boundary (2026-11-19).** Use English between agents of all families, including OpenAI, Anthropic and Gemini: task packets, IRC, plans, reviews, verification findings and handoffs. Keep quoted source text, errors, commands, paths and identifiers verbatim. Do not naturalize internal traffic.
- **Windows broker clients** (no bash/jq, no rotation service): run `powershell -ExecutionPolicy Bypass -File ~/.omp/agent/managed-skills/model-routing/headroom.ps1` instead of `headroom.sh`. Use the same native named task agents as on Linux.
- Always set `agent` explicitly to a model agent (`swe`, `luna`, `deepseek`, `minimax`, `sol`, `terra`, `astra`, `opus`, `sonnet`, `haiku`, `fable`, `muse`, `gemini`, `coder`, `reviewer`) or to a fixed-purpose agent (`ci`, `committer`, `pr`, `reporter`, `naturalizer`). Omitting `agent` runs the generic `task` agent (now `opus`, falling back to GPT-6.2 Astra, then GPT-6.1 Sol, then SWE-2; user, 2026-11-04, Astra-first 2026-11-26), which is still not a routing decision. Grok is disabled (2026-10-07) and MiMo (`mimo`) is retired (2026-10-18, superseded by `deepseek` V4.1-Flash-1017 and `minimax` M3.1-Flash).
- **Roles (2026-11-24): Astra-first, backend in pairs.** Ordinary non-frontend implementation goes to GPT-6.2 Astra (`astra`; user: "구현도 다 astra", "astra쓰다가 막히면 sol로 폴백"). Backend implementation always runs as a pair, Astra plus Opus on the same slice, never Astra alone (user: "백엔드 구현 항상 pair로 opus도 쓸것"); give each a distinct owned part or have one implement while the other cross-implements/verifies, with one integration owner per path. GPT-6.1 Sol replaces Astra in any slot only when Astra is unavailable, blocked or out of quota. The Gemini `coder` still takes real independent slices.
  - **Codex capacity (user, 2026-11-24).** Spend the available ChatGPT subscription quota on useful work instead of preserving it: GPT-6.2 Astra for implementation, deep logic, review and bug hunts, with GPT-6.1 Sol as fallback when Astra is blocked. Both stay on `ultrafast`. Two OpenAI verdicts are not cross-family independence; keep an eligible Fable or Neon reviewer for OpenAI-authored work. Do not create filler tasks or repeat a completed review just to consume quota. The rotation service chooses the nearest weekly reset first, including accounts more than 24 hours from reset. Native automatic Codex saved resets are authorized for 5h and weekly limits, including the last credit; new purchases and automatic top-ups are not.
  - **`opus`** (omit `effort`): owns frontend, UI and product copy; also takes a share of backend, scripts, integration and tests. Up to 10 concurrent. If unavailable, wait or ask before reassigning frontend.
  - **`fable`** (Claude Fable 5.2; omit `effort`, the agent default is high; user, 2026-11-10: "fable5.2가 opus5.5보다 좋은게 확실해서 메인 플래너나 리뷰어로"): the planner and the reviewer. Plans and design advice, cross-verification of every slice (correctness, edge cases, contracts, security against the spec), second opinions, and the final whole-change review. Spends its own `Claude 7 Day (Fable)` window. Up to 10 concurrent. NEVER implementation, docs, READMEs, changelogs, tests, or any other writing.
  - **`astra`** (GPT-6.2 Astra, omit `effort`): the default non-frontend implementer, including deep backend, authz, concurrency and crash-consistency work. Also takes planning and review alongside `fable`, plus research, scans and verification. `sol` and `astra` use the user's selected Codex tier (currently `ultrafast`).
  - **Neon reviewer:** Select `agent: reviewer` for the read-only Google seat at `xhigh`. Give it the same spec, base ref and scope as `fable` and `astra`. Skip the seat if unavailable; do not substitute another model.
  - **Devin is `swe` only (user, 2026-11-15: "swe-2 나 그런거 전용이야"):** spend the Devin quota on the SWE models (`swe-2`, `swe-2-flash`, `swe-2-fast`) through the `swe` agent; no Gemini, Claude or fusion models via `devin/…`.
  - **Native Google routing:** Select named OMP task agents on `google-ai-ultra/gemini-4-neon`. Use native Google AI Ultra usage for quota decisions; never route through Devin or CommandCode. An unavailable route is not proof of exhausted quota. Do not substitute another model for `naturalizer`.
  - Before a slice counts as done, resolve independent review findings. Fable and Astra are the core plan/review pair; review implementation with other families, adding Neon where it matters. Do not count Astra as independent of Sol, or the Google `reviewer` as independent of the Google `coder`.
  - **`sol`** (GPT-6.1 Sol, omit `effort`): fallback only, for any `astra` slot when Astra is unavailable, blocked or out of quota. Do not use `terra` or `sonnet` for routine work while this policy stands.
  - Select `agent: gemini` for research, vision, summaries and other worker roles specified by the packet’s `Role:` line.
  - Select `agent: coder` for independent implementation slices. Supply owned paths, acceptance criteria and allowed checks. Independently verify its handoff.
  - **`haiku`**, **`luna`**: not used for research or scans while this rule stands; `astra` takes those slots.
- **Scale.** Across independent slices and waves, rotate ordinary non-frontend work among Astra, Gemini `coder` and Opus by fit and remaining quota (Sol only when Astra cannot run). Keep one integration owner per shared file; don't create filler slices to balance counts.
  - Codex family (`astra`, `sol`): no per-session cap unless live headroom says otherwise.
  - Claude family: up to 10 concurrent `opus` and up to 10 concurrent `fable`.
  - The live numbers come from `headroom.sh` (`SUBAGENT BUDGET`) and the service's routing directive; they override this list when they differ.
- **Wrap-up roles are mandatory.** Main runs `ci` for CI, `reporter` for report evidence, and `committer` and `pr` for read-only `COMMIT PLAN` and `PR DRAFT` handoffs. Main applies the plans, runs permitted GitHub writes and verifies the results. For an update, pass the existing PR number, title and body as source material. Select each role by name in `task`.
- **Korean for people, via Gemini.** Before a session reply or report, Slack post, GitHub PR/comment/commit message, human-facing doc or Korean UI copy is delivered, Main sends one English intent packet to `naturalizer` (Gemini Neon) with `target_language: ko`, audience, register and exact literals to retain. Verify facts and formatting against the intent, then use only the Korean deliverable. Do not publish the English handoff or replace Gemini with inline Korean from OpenAI or Anthropic. If Gemini is unavailable, hold the human-facing draft and report the block. When Main itself is `gemini-4-neon`, use the naturalization workflow in place; never spawn a second naturalizer.
- Outside `gpai-monorepo`, the same balanced implementation rule applies; `deepseek`/`minimax`/`swe` only as extra review opinions.
- `muse`, `deepseek`, and `minimax` never touch gpai-monorepo; `muse` never touches company code, and no CommandCode route (`deepseek`, `minimax`, `muse`) ever receives credentials, API keys, or customer/personal data.

## Project rules

Per-repository rules live under `~/.omp/agent/rules/projects/<repo>/`. omp itself loads only the top level of `rules/`. They are kept out of the repository's own `.omp/` because those files are uncommitted and other worktrees would never see them. Identify the repository from `git remote get-url origin` (worktrees share it), not from the directory path. Repositories listed in `rules/projects/origins.local.txt` get their rules file appended to the system prompt of every prompt, in Main and in every subagent, by `extensions/project-rules.ts` (2026-11-27, ledger row `project-rules-injected`); look for the `<project-rules>` block. Unlisted repositories still need the rules read on demand:

| origin | rules | what it means |
|---|---|---|
| `weareteamturing/gpai-monorepo` (any worktree, including `~/.herdr/worktrees/gpai-monorepo/*`) | `~/.omp/agent/rules/projects/gpai-monorepo/workflow.md` (auto-injected) | Follow it from the first turn; no separate read needed. Packets still cite `Project rules: ~/.omp/agent/rules/projects/gpai-monorepo/workflow.md §<section>` for the sections that apply. No `muse`, `deepseek`, or `minimax`. Every reply to the user is in Korean, from the first turn (identifiers, paths, commands verbatim). |
| `sharosoo/tessel` (any worktree) | `~/.omp/agent/rules/projects/tessel/workflow.md` | Main reads it and IMP-0004 (committed in the repo) before planning. Every packet includes `Project rules: ~/.omp/agent/rules/projects/tessel/workflow.md §<section>`. Contributor-safe: `muse` allowed. |

Subagents of an auto-injected repository receive the rules through the extension when their cwd is inside it; for other repositories the packet line is how they get them. To add a repository: create `rules/projects/<repo>/`, add a row here, and add `<owner>/<repo> <relative path>` to `origins.local.txt` for auto-injection.

## Effort

`effort` maps to the model's lowest, middle or top level; the top is clamped to xhigh. A missing `effort` uses the agent's default thinking level.
For reviews and bug hunting, use `effort: "hi"` on Sol, Astra, Fable and Opus (the supported top level, capped at `xhigh`); Neon uses its `xhigh` reviewer preset. Ordinary implementation keeps the defaults below.

| agent | for real work | `hi` only when |
|---|---|---|
| `sol` | **omit `effort`** (= high). GPT-6.1 Sol needs high effort to reason. Never `lo`/`med` | the hardest problem → xhigh |
| `terra` | **omit `effort`** (= medium) | — |
| `astra` | **omit `effort`** (= high; user, 2026-11-06) | the hardest problem → xhigh |
| `opus` | **omit `effort`** (= high; user, 2026-11-06) | the hardest problem, or after a high attempt failed → xhigh |
| `fable` | **omit `effort`** (= high; Fable 5.2, user, 2026-11-10) | the hardest architecture or review question → xhigh |
| `swe` | `hi` for normal slots, `med` for fill-in | — |
| `deepseek` | omit (`high`) for normal coding/reviews, `lo` (`low`) for fill-in/scans | hard bug-hunting → `hi` (`max`) |
| `minimax`, `luna`, `sonnet`, `haiku` | omit | — |

Never use `hi` for search, reading or summaries.
