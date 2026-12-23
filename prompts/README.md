# Prompt library

Versioned prompts used to **design and build** HappyGut (build provenance), and prompts that **run inside** the product (runtime). Each file records its purpose, the tool, the date and what it produced.

| ID | File | Category | Purpose |
|---|---|---|---|
| P-001 | [`build/001-strategy-planning.md`](build/001-strategy-planning.md) | Planning | Step-by-step strategy from the participant guide + project context |
| P-002 | [`build/002-portal-narrative-rewrite.md`](build/002-portal-narrative-rewrite.md) | Documentation | Public summary, problem and solution rewrite |
| P-003 | [`build/003-data-lifecycle-design.md`](build/003-data-lifecycle-design.md) | Data architecture | Full data lifecycle design |
| P-004 | [`build/004-scope-honesty-check.md`](build/004-scope-honesty-check.md) | Review | Tick-only-if-real rule, lean prototype scope |
| P-005 | [`build/005-ai-architecture-design.md`](build/005-ai-architecture-design.md) | AI architecture | Prompts, models, RAG, MCP, agents, evaluation, guardrails |
| P-006 | [`build/006-step0-foundation.md`](build/006-step0-foundation.md) | Project setup | Free-only audit, architecture, Spec-Kit, skeleton, gateway |
| P-007 | [`build/007-engine-and-seeds.md`](build/007-engine-and-seeds.md) | Implementation | Verdict engine, red-flag sentinel, Trigger Discovery, knowledge seed drafts |

Build-phase prompts (Spec-Kit specs, Lovable UI, /docs module, MCP servers) are added as they're used. Runtime prompts live in `runtime/`:

| Prompt | Job |
|---|---|
| `meal-perception` | Reads the dishes in a photo or a typed meal |
| `dish-ingredients` | Lists the usual ingredients of a dish we have no recipe for; the person confirms them |
| `meal-explanation` | Words the explanation from the evidence only |
| `ask-plan`, `ask-answer` | Ask HappyGut: picks a tool, then writes the answer |
| `g1-context-header`, `g2-dish-aliases` | Offline jobs: headers for paper passages, dish spellings |

Each version is pinned and evaluated in [`evals/prompts.json`](../evals/prompts.json).
