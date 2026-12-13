# Finding the right passage (retrieval evaluation, R2)

Run on 2026-12-13 by `uv run python -m happygut_api.evaluate_rag`; raw numbers in `rag.json`, grades in `rag_labels.json`. Corpus: 30 open-access CC BY papers, 842 passages (`data/seeds/corpus/`, licences in `docs/03-data.md` OD-17). Embeddings: gemini-embedding-001, 768 dimensions; context headers: 842 of 842 passages.

Questions: 56 the app itself asks (one per food component × diagnosis × disease state, built from the engine's facts, never from what the person typed), 20 free-form questions in English and 6 in Bangla (`sets/rag_questions.json`), written by the coding agent.

**Grades come from an LLM judge (gemini-flash-lite-latest), not from clinicians or dietitians.** Every passage any method put in its top 5 was graded 2 (answers the question), 1 (related) or 0 (not about it), so the numbers at 5 are fully judged for every method. Grades so far: 466 answer, 635 related, 99 not about it.

- Found = share of questions with at least one answering passage in the top 5
- MRR = 1 / rank of the first answering passage (0 when none)
- nDCG = graded ranking quality against the best order of the judged passages (1 = perfect)
- Precision = share of the top 5 that answers

**Graph-guided** methods walk the knowledge graph (`happygut_pipelines.graph_rag`): food component → Rule Cards for that diagnosis and state → the papers they cite → those passages, with the passage holding a Rule Card's verified quote first, then fuse that ranking with the named search. Graph: 25 Rule Cards (18 cite a paper in the corpus), 27 quoted passages, 109 dishes. App questions pass their situation directly; free questions are linked from their text (dish names and the app's component labels).

## The app's queries

| Method | Found | MRR | nDCG@5 | Precision@5 | Median time |
|---|---|---|---|---|---|
| keyword | 73% | 0.50 | 0.63 | 30% | 2 ms |
| keyword + headers | 79% | 0.51 | 0.63 | 32% | 2 ms |
| embedding | 75% | 0.66 | 0.75 | 43% | 0 ms |
| embedding + headers | 89% | 0.69 | 0.79 | 48% | 0 ms |
| hybrid | 82% | 0.60 | 0.73 | 40% | 2 ms |
| hybrid + headers | 82% | 0.62 | 0.74 | 42% | 2 ms |
| graph + keyword + headers | 82% | 0.58 | 0.72 | 41% | 2 ms |
| graph + embedding + headers | 82% | 0.76 | 0.81 | 49% | 0 ms |
| graph + hybrid + headers | 79% | 0.63 | 0.75 | 43% | 2 ms |

## Free-form, English

| Method | Found | MRR | nDCG@5 | Precision@5 | Median time |
|---|---|---|---|---|---|
| keyword | 85% | 0.75 | 0.73 | 49% | 2 ms |
| keyword + headers | 80% | 0.69 | 0.73 | 49% | 2 ms |
| embedding | 90% | 0.88 | 0.91 | 77% | 0 ms |
| embedding + headers | 90% | 0.90 | 0.92 | 74% | 0 ms |
| hybrid | 90% | 0.80 | 0.88 | 71% | 2 ms |
| hybrid + headers | 90% | 0.84 | 0.87 | 67% | 2 ms |
| graph + keyword + headers | 80% | 0.72 | 0.77 | 53% | 2 ms |
| graph + embedding + headers | 90% | 0.90 | 0.88 | 67% | 0 ms |
| graph + hybrid + headers | 90% | 0.81 | 0.86 | 68% | 2 ms |

## Free-form, Bangla

| Method | Found | MRR | nDCG@5 | Precision@5 | Median time |
|---|---|---|---|---|---|
| keyword | 0% | 0.00 | 0.00 | 0% | 2 ms |
| keyword + headers | 0% | 0.00 | 0.00 | 0% | 2 ms |
| embedding | 67% | 0.58 | 0.68 | 33% | 0 ms |
| embedding + headers | 83% | 0.64 | 0.86 | 57% | 0 ms |
| hybrid | 67% | 0.58 | 0.68 | 33% | 2 ms |
| hybrid + headers | 83% | 0.64 | 0.86 | 57% | 2 ms |
| graph + keyword + headers | 33% | 0.22 | 0.24 | 13% | 2 ms |
| graph + embedding + headers | 100% | 0.72 | 0.90 | 57% | 0 ms |
| graph + hybrid + headers | 100% | 0.72 | 0.90 | 57% | 2 ms |

## The quote the app shows

For each of the 56 app queries the app picks one sentence from the top 5 passages that names the food component and isn't about methods, medicine or animals. A quote was found for 56. The judge graded the sentence itself as support for the verdict: 30 state a finding or advice, 24 only mention the food (definition or background), 2 not useful (unjudged: 0). With no quote, the explanation uses the Rule Cards only.

| Ranking the quote is picked from | Quote found | Finding or advice | Only mentions the food | Not useful | Unjudged |
|---|---|---|---|---|---|
| hybrid + headers (the app today) | 56/56 | 30 | 24 | 2 | 0 |
| graph + hybrid + headers | 56/56 | 31 | 24 | 1 | 0 |

## Do two judges agree?

A second judge (openai/gpt-oss-120b, another model family) graded the same passages for 10 questions (126 grades): same grade 70%, Cohen's κ 0.51, same answer to 'does it answer the question?' 80%.

## Do explanations stay true to their sources?

`uv run python -m happygut_api.evaluate_answers` (2026-12-11): the 12 explanation meals of the router benchmark (6 English, 6 Bangla, a simulated patient with Crohn's disease in a flare), written by openai/gpt-oss-20b with and without the paper passages. Faithfulness = share of sentences the cited evidence supports, judged sentence by sentence by gemini-flash-lite-latest (another model family), as Ragas defines it.

| | Meals | Passed the app's guard | Packet had a paper | Cited a paper | Faithfulness |
|---|---|---|---|---|---|
| with papers | 12 | 12 | 10 | 10 | 94% |
| without papers | 12 | 12 | 0 | 0 | 88% |

## Limits

- A small corpus (30 papers). Retrieval is for exact, cited sentences; it doesn't decide any verdict.
- Grades are an LLM's, pooled from these methods only; a passage no method ranked in the top 5 was never graded.
- The questions were written by the coding agent, and the app's queries are templates, so real questions will be messier.
- Query embeddings are computed offline; free-form questions use them too, so times exclude the embedding call (about 0.3–1 s live).
- The quote picker (hybrid search, top 5 passages, findings and advice preferred) was chosen on these same 56 app queries against keyword-only and embedding-only picking (30, 31 and 21 sentences graded 'finding or advice'), so its number is optimistic.
- Only 6 Bangla questions: enough to show that keyword search can't read Bangla and embeddings can, not to rank methods.
