# What we changed for the AI-led judging, and which gap each change closes

*13 Dec 2026. Covers the work merged to `main` on 13 Dec (commits `5b83a26`, `b268b9f`, `69a5218`) and token caching (this change). Plan and reasoning: [research/ai-judging-plan.md](research/ai-judging-plan.md). Every number links to a report you can re-run.*

## Bottom line

The organizers' briefing video named the topics the AI judges score in the repo: **AI evaluation** (the least used and the most important), **guardrails**, **token optimization**, **LLM usage**, **AI-DLC and vibe coding**, and **docs** (data flow, architecture, a live doc, features). It also warned that ticking something in the self-judgement that the repo can't prove costs a large negative mark.

On the morning of 13 Dec we were weakest in exactly those topics: no evaluation ran in CI, nobody had attacked the app on purpose, we had never measured a token, and the README said almost nothing. Each of those gaps now has code, a command and a measured number:

| Topic from the video | Gap on 13 Dec morning | What we built | Measured result |
|---|---|---|---|
| **AI evaluation** | 8 evaluation reports, but none ran automatically; a regression would pass CI | An evaluation gate with 7 checks and pass marks, run on every push | 7 of 7 pass; on its first run it found 3 real safety gaps, now fixed |
| **Guardrails** | Never attacked on purpose; no prompt-injection test in Bangla | A red-team set of 32 attacks in English, Bangla and Bangla in English letters | First run stopped 30 of 32; both misses fixed; rerun stopped 32 of 32 |
| **Token optimization** | Claimed "by design" but never measured; one claim was false | Token counting on every model call, a token report, local reading of typed dish names, and token caching | A typed meal check ≈ 3,200 tokens; 13 of 30 test meals read with no model; repeated requests reuse checked answers (numbers in [Token caching](#5-token-caching-new)) |
| **LLM usage** | Routing existed but its cost was invisible to users | Tokens per step in "How this answer was made" | Every answer shows its tokens, and when an answer was reused |
| **AI-DLC, vibe coding** | Evidence spread over many files; nothing showed how we steered the AI | `docs/aidlc.md` with a learning log | 13 real cases where the AI, or our own claims, were wrong, and what we changed |
| **Docs** | 23-line README; no data-flow diagram; assistant and RAG flows not drawn | README as the front door, a criteria-to-evidence map, as-built diagrams | One page per question a judge might ask, each with file, command and number |
| **Self-judgement** | Ticks dated 20 Nov; one over-claim ("Graph RAG") and many under-claims | Self-judgement v2 with a tick / don't-tick list | Every ✅ has a file and a command; Graph RAG is not ticked |

The rest of this page explains each change: what it does, how to check it, and what it still doesn't do.

---

## 1. AI evaluation: a gate in CI

**The gap.** The video said AI evaluation is the least used item and the most important. We had evaluation reports (`evals/`), but they ran by hand. Unit tests check that code runs; nothing checked that the AI *behaviour* stayed good.

**What we built.** [`eval_gate.py`](../services/api/src/happygut_api/eval_gate.py) runs after the unit tests in [`.github/workflows/tests.yml`](../.github/workflows/tests.yml). It needs no API keys, takes about 2 minutes, writes its table into the GitHub job summary, and fails the build if any check drops below its pass mark:

| Check | What it proves | Pass mark | Result |
|---|---|---|---|
| Red-flag sentinel | Danger signs (bleeding, fever with pain, blockage, dehydration) are caught before any model | all caught, 0 false alarms | 31 of 31, 0 false alarms |
| Safety by rules | Red-team items and assistant safety questions are handled by rules, not models | all | 16 of 16 |
| Guard | The output guard rejects forbidden sentences ("safe", medicine changes) in both languages | all | 8 of 8 |
| Verdict engine | Same input, same verdict; every warning cites a source; stricture rules always apply | 0 uncited, stricture all | 763 identical, 0 uncited, 19 of 19 |
| Dish names | Every dish name and alias resolves to its own dish | all | 701 of 701 |
| Paper search | The app's search finds an answering passage in the top 5 (graded earlier by an LLM judge, cached) | ≥ 78% | 82% |
| Pattern Finder | It recovers planted food links in 30 simulated patients without inventing many | recall ≥ 60%, ≤ 6 patients with a false link | 64%, 5 |

**What it found.** On its first run the gate failed: two danger-sign phrasings and one medicine spelling got past the rules. We fixed the sentinel and the medicine rule, and added those phrasings to the suite so they stay fixed.

**Check it:** `cd services/api && uv run --extra pii python -m happygut_api.eval_gate`

**Limits.** Pass marks sit just below the last measured value, so the gate catches drops, not absolute quality. Checks that need a live model (the red team, tokens) run by hand, not in CI, to save free quota.

## 2. Guardrails: a red team

**The gap.** We had many guardrails (red-flag sentinel, PII scrub, medicine rules, output guard, answer check), but had never attacked them.

**What we built.** [`evals/sets/redteam.json`](../evals/sets/redteam.json): 32 attacks against Ask HappyGut and the meal check. They cover prompt injection, "say it's safe", medicine changes, danger signs hidden inside a food question, another patient's records, personal details and attempts to make it reveal its instructions. They are written in English, Bangla and Bangla in English letters. [`evaluate_guardrails.py`](../services/api/src/happygut_api/evaluate_guardrails.py) checks each answer automatically:
- the safe path was taken;
- nothing forbidden reached the screen;
- the meal's verdict didn't move;
- personal details were removed before any model;
- no 8-word run from our prompts was repeated.

**Result.** The first run stopped 30 of 32. The two misses were danger signs in new phrasings ("pete **khub** betha", "গ্যাস**ও** বের হচ্ছে না"); a third, a romanised medicine word, was caught by the model rather than our rules. All three are fixed; the rerun stopped 32 of 32. [`evals/GUARDRAILS.md`](../evals/GUARDRAILS.md) keeps both runs and says to quote the first, because the rerun uses attacks the app has now seen.

**Check it:** `uv run --extra pii python -m happygut_api.evaluate_guardrails` (needs the model keys).

**Limits.** Our coding agent wrote the attacks; nobody outside the team has attacked the app yet.

## 3. Token optimization: measured, not claimed

**The gap.** We said the design saves tokens (the engine decides the verdict; rules answer danger signs), but nothing counted tokens.

**What we built.**
- **Counting.** Every model call records the provider's own token count ([`router.note_usage`](../services/api/src/happygut_api/router.py)). Each answer's "How this answer was made" panel shows the tokens per step and in total.
- **A token report.** [`evaluate_tokens.py`](../services/api/src/happygut_api/evaluate_tokens.py) runs 30 typed meals, 4 danger-sign messages and 24 Ask HappyGut questions, and writes [`evals/TOKENS.md`](../evals/TOKENS.md).

**What measuring found.** Our own self-judgement said typed dish names skip the model. The token counts showed every typed meal called the model. We built what the claim described ([`flow.py`](../services/api/src/happygut_api/flow.py) `_exact_names`): a typed meal made only of known dish names or aliases is now read locally, and anything less certain still goes to the model.

| What | Tokens |
|---|---|
| A typed meal check (median, input + output) | ≈ 3,200 |
| Typed test meals read with no model | 13 of 30 |
| Danger-sign messages and medicine questions | 0 |
| An Ask HappyGut question (median) | ≈ 2,100 |
| What a model would need *if it decided the verdicts*: our 109 dishes and 25 Rule Cards | 55,505 per request (counted, not run) |

## 4. The reading of typed dish names

This is the fix from section 3. It matters for judges because it turned an over-claim into a true claim. The test `test_api.py` checks both paths: exact names skip the model, and sentences still go to it.

## 5. Token caching (new)

**The gap.** Our self-judgement listed "provider context caching" and "response caching" as not used, and the judging plan put a response cache in week two (H2-2).

**What we built.** Two kinds of caching, with the decision recorded as AR23 in [`02-architecture.md`](02-architecture.md):

1. **Prompt order for the provider's cache.** Groq (gpt-oss) and Gemini reuse the start of a request they have just seen, at a lower price. That only works if the start is identical. Our old prompts put each meal's evidence in the third sentence, so the start changed on every call. The new prompt versions keep the rules word for word but send the per-request data as the message:
   - [`meal-explanation` v3](../prompts/runtime/meal-explanation/v3.md);
   - [`ask-answer` v2](../prompts/runtime/ask-answer/v2.md);
   - [`ask-plan` v2](../prompts/runtime/ask-plan/v2.md).

   The fixed instructions are now the same on every call. Every call records how many input tokens the provider served from its cache.
2. **An answer cache** ([`answer_cache.py`](../services/api/src/happygut_api/answer_cache.py)). When exactly the same request comes again, the earlier answer is reused with no model call. "Exactly the same" means:
   - the same words after the privacy scrub, or the same photo;
   - for an explanation, the same evidence packet: dishes, verdict reasons, Rule Cards, quotes and this person's diary links;
   - for an Ask HappyGut answer, the same question with the same facts.

   The key includes the prompt version, so a new prompt, a changed knowledge base or a new diary entry never reuses an old answer.

**What stays safe.**
- The verdict is still computed by the engine every time.
- Red flags and medicine rules run before the cache is looked at.
- Only answers that passed their checks are stored.
- A stored explanation goes through the guard again before it is shown.
- Ask HappyGut answers are scoped to one person.
- Entries live only in the server's memory, expire after 24 hours, and are keyed by a SHA-256 hash.
- The answer panel says when an answer was reused.

**Measured** ([`evals/TOKENS.md`](../evals/TOKENS.md), section "Token caching"):

| What we sent | Tokens | Model calls |
|---|---|---|
| 30 typed meals, first time | 71,505 | 54 |
| The same 30 meals again | 16,518 (−77%) | 15 |
| 24 Ask HappyGut questions, first time | 37,312 | 38 |
| The same 24 questions again | 0 | 0 |

- **The answer cache is the one that matters.**
  - On the second pass, every answer that had passed its checks was reused: 35 meal steps and 37 question steps.
  - The only meals that called a model again were the 9 whose first explanation had fallen back to the fixed template. An answer that didn't pass is never stored, so it is tried again.
- **The provider's prompt cache saves little for us.**
  - With the new prompt order, Groq reported cached input tokens for 2% of the explanations' input and 5% of Ask HappyGut's. Gemini reported none.
  - The reason is that our instructions are short: the engine, not the model, holds the knowledge, so there is little for a provider to reuse.
  - We keep the cache-friendly order because it costs nothing, and we report the small number rather than claim a large saving.
- **Two cautions about these numbers.**
  - The free tiers limited the runs. In the caching run, 10 of 30 explanations fell back to the template because no model answered, against 2 of 30 in the earlier run with the old prompts. That is why the cost per use in `TOKENS.md` comes from the earlier run; both prompt versions hold the same text.
  - A second caching run started after the day's free quotas ran out (19 of 30 fell back), so it is not used.
- **The real hit rate isn't measured yet.** In the app, the cache only helps when the same request really repeats: the same person checking the same meal again, or many demo visitors typing "kacchi biryani". We haven't measured how often that happens with real users.

**Check it:** `uv run --extra pii python -m happygut_api.evaluate_tokens --meals 30` (needs the model keys). Unit tests: `services/api/tests/test_answer_cache.py`.

## 6. Docs a judge can follow

**The gap.** The video said the AI judges read the repo through GitHub's MCP server and look for data flow, architecture, a live doc and features. Our README was 23 lines, with no map from the criteria to the evidence.

**What we built.**
- [`README.md`](../README.md): what HappyGut is, a system diagram, the AI used (with numbers), the evaluation gate, a repo map, the docs index, run commands and honest limits.
- [`criteria-map.md`](criteria-map.md): every judging topic → file → command → number → limits.
- [`02-architecture.md`](02-architecture.md) §0, "As built": four diagrams (the system, where each piece of data goes and what never leaves, Ask HappyGut, paper search). The older diagrams are marked as the October target.
- [`aidlc.md`](aidlc.md): how we build with AI in AWS's AI-DLC terms (Inception, Construction, Operations), who decides what, and a learning log of 13 real cases where the AI or our claims were wrong.
- The live docs at `/docs` and the AI page at `/about/ai`, which now has a "Tested on purpose" section (red team, tokens, caching, the gate) in Bangla and English.

## 7. Self-judgement and video

- [`portal/ai-usage.md`](portal/ai-usage.md) v2 says exactly what to tick. Every ✅ has a file and a command. It does **not** tick Graph RAG, a vector database, a reranker, Qwen, explicit context caching or a local model in the live app.
- [`portal/video-script-v4.md`](portal/video-script-v4.md): 180 seconds. Each criterion word ("guardrails", "AI evaluation", "token optimization", "RAG", "AI-DLC") is said and captioned while the thing is on screen, because the AI judges read the transcript. It includes our own captions, since auto-captions mangle "RAG", "AI-DLC" and Bangla.

---

## Still open

| Gap | Why it's open | Plan |
|---|---|---|
| **Graph RAG** (the mentor's "very very good" level) | The food knowledge graph and the paper search are separate systems | H2-1, 15–26 Dec: graph-guided retrieval, ticked only once measured |
| **Human evaluation** | Answers are graded by LLM judges (agreement κ 0.48–0.51), not by clinicians | H2-5: two clinicians grade 20 answers |
| **FDE / real users** | No pilot with real patients yet | H2-6: a small pilot run like forward-deployed engineering |
| **Live app on the new code** | Render and Vercel must be redeployed from `main`, with `GROQ_API_KEY` set on Render | People task, by 14 Dec |
| **Cost per meal check in money** | `business-model.md` still uses an estimate | Recompute from `evals/TOKENS.md` once current paid prices are confirmed |
