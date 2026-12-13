# The finals video (v4, 13 Dec 2026): written for AI judges first

**Owner:** Nusayba (voice and edit), Raiyan (screen recording). **Upload by 14 Dec**, then put the link in the portal.

**What changed from v3** ([`video-script.md`](video-script.md), 19 Nov): the first judges are three AI models. They read the **transcript** and the **on-screen text**, score whether each challenge was met, and rate the innovation from 1 to 5. Something shown but never named may score nothing. So in v4, each technical claim is **said, shown and captioned at the same moment**, in the judges' own words: AI-native, guardrails, AI evaluation, token optimization, model routing, contextual RAG, AI-DLC, MCP. Keep Nusrat's plate story from v3 for the human judges.

**Rules:**
- Only show what works on the live link today.
- Every number comes from [`claims.md`](claims.md).
- Say "simulated" whenever Nusrat or the cohort appears.
- Never say "safe", "caused", "clinically validated" or "AI decides". Say "we tested graph RAG and kept hybrid", never "we use graph RAG".

## 1. Script (180 seconds, five segments)

About 375 spoken words at ~2.1–2.5 words a second (updated 13 Dec with the evaluation gates, the Graph RAG result, the cache, Langfuse and `/docs`). Captions go in the lower third, white on dark green. Put a small segment label in the top corner.

| Time | Screen | Say | On-screen caption |
|---|---|---|---|
| **0:00–0:25 Problem** | A Bangladeshi wedding plate; Nusrat (simulated) hesitating | "Nusrat has Crohn's disease. There's no cure, and what triggers a flare is different for every patient. In a survey of 255 British South Asians with IBD, 89% avoided foods to prevent a flare, but people's own food blame is often wrong. In Bangladesh, most patients have no dietitian and no app in their language." | "IBD triggers are personal. Guessing is often wrong." (source in small grey: Crooks 2022; Pearson 1983) |
| **0:25–0:55 Solution** | App home screen in Bangla, then the one-line flow | "HappyGut is an AI-native companion in Bangla and English. Its core idea: **AI perceives and explains, a tested engine decides.** A chatbot guesses; HappyGut reads the plate, computes the verdict with cited rules, and learns *her* triggers from her own diary. That's what's new: personal, measured, and unable to call a food 'safe'." | "Disruptive: AI perceives and explains, a tested engine decides" |
| **0:55–1:15 Demo 1: meal check** | Type `kacchi biryani, borhani` → verdict → open "How this answer was made" | "She types her lunch. Both names are known dishes, so **no model is needed to read them: zero tokens.** The verdict comes from the engine. A second model, chosen by our **model router**, explains it and quotes one sentence from a research paper." | "Model routing · read locally: 0 tokens · verdict: engine, no AI" |
| **1:15–1:30 Demo 2: RAG** | Tap the paper quote card | "That quote comes from **contextual hybrid retrieval**: 30 open-licence papers, split by section, each passage with an AI-written context header, searched by keywords and embeddings together." | "Contextual hybrid RAG: 30 CC BY papers · 842 passages · answer in top 5 for 82% of the app's questions" |
| **1:30–1:45 Demo 3: Ask HappyGut** | `/ask` in Bangla: "গতকাল আমার শরীর খারাপ ছিল কেন?" | "She asks in Bangla why yesterday was bad. The assistant picks a tool, reads her own diary, and answers with her numbers, not from its memory." | "Tool-using agent · her diary, not model memory" |
| **1:45–1:55 Demo 4: guardrails** | Type a danger sign (heavy bleeding) → red-flag screen | "And when she types a danger sign, all food advice stops. Rules catch it before any AI runs." | "Guardrails: danger signs → doctor, no AI" |
| **1:55–2:35 AI approach: how we know it works** | Quick cuts: `evals/GUARDRAILS.md` runs table → GitHub Actions job summary with the gate table → `evals/RAG.md` table (graph rows) → Langfuse trace → `docs/aidlc.md` learning log | "We measure every AI part before we claim it. A **red team** of 32 attacks: the first run stopped 30, and we fixed the other two. Every push runs our **AI evaluation gate**, and CI breaks our safety layers on purpose to prove the gate notices. No prompt ships without a passing score. We tested **graph RAG** too; hybrid search scored higher, so we kept hybrid. **Tokens** are counted on every answer, explanations are **cached**, and Langfuse traces each check. Built with an **AI-DLC**: specs, Claude Code, reviewed pull requests, and a learning log of what the AI got wrong." | "Red team: 30/32 first run → fixed" · "AI evaluation gate in CI, tested to fail" · "Prompt-version gate" · "Graph RAG measured: 79% vs hybrid 82% → kept hybrid" · "~3,200 tokens per check · cached explanations · Langfuse" · "AI-DLC + vibe coding with Claude Code" |
| **2:35–3:00 Impact and next** | `/docs` (live feature matrix) → `/about/ai` → Settings "Your data" → team on screen | "Everything is open on our **live docs** and AI transparency pages, in Bangla and English, and her data is hers to download or delete, under Bangladesh's 2025 data ordinance. HappyGut Plus costs 149 taka a month; safety stays free. Next: a Dhaka clinic pilot. Every patient you saw is simulated. We're HappyGut." | "happygut-web.vercel.app/docs · BDT 149/month · safety free · all patients shown are simulated" |

**If the finals allow more than 180 seconds,** lengthen the AI-approach segment. Show the MCP servers and the router benchmark there, not more demo.

## 2. Words the transcript must contain

Tick each after the edit. Read the auto-transcript on YouTube to check.

- [ ] AI-native · disruptive
- [ ] model router / model routing
- [ ] contextual (hybrid) retrieval / RAG
- [ ] tool-using agent (Ask HappyGut)
- [ ] guardrails · red team / red-teamed
- [ ] AI evaluation · evaluation gate · prompt
- [ ] graph RAG (as tested, not used)
- [ ] tokens · cached
- [ ] live docs
- [ ] AI-DLC · Claude Code (vibe coding)
- [ ] Bangla · privacy / data ordinance
- [ ] simulated

## 3. Captions and description

1. **Upload our own captions.** Don't rely on auto-captions: they mangle "RAG", "AI-DLC" and every Bangla line. Two ready files, made from the "Say" column:
   - **Best:** [`video-v4-transcript.en.txt`](video-v4-transcript.en.txt). In YouTube Studio → **Subtitles → Add language: English → Add → Auto-sync**, paste it, and YouTube times it to your actual voice-over. Then fix any line where the voice-over differs from the script.
   - **Or:** [`video-v4-captions.en.srt`](video-v4-captions.en.srt) (**Upload file → With timing**). Its timings are spread evenly inside each segment, so check them against your edit.
   - Add Bangla captions for the Bangla lines on screen.
2. **YouTube description** (paste and fill):

```
HappyGut: an AI-native companion for Crohn's disease and ulcerative colitis, in Bangla and English.
AI perceives and explains; a tested engine decides.

0:00 Problem
0:25 Solution
0:55 Demo: meal check, model routing, 0-token local reading
1:15 Contextual hybrid RAG over 30 CC BY papers
1:30 Ask HappyGut: a tool-using agent over her own diary
1:45 Guardrails: danger signs stop all advice
1:55 How we know it works: red team, AI evaluation gate in CI (tested to fail), prompt-version gate, graph RAG measured against hybrid, tokens, explanation cache, Langfuse, AI-DLC
2:35 Impact: live docs, privacy, price, next steps

Live app: https://happygut-web.vercel.app (test accounts with simulated patients)
Live docs (architecture, data flow, live features, evaluations): https://happygut-web.vercel.app/docs
Code: https://github.com/RyanAhmed911/HappyGut
Evidence for every claim: https://github.com/RyanAhmed911/HappyGut/blob/main/docs/criteria-map.md
Evaluations: https://github.com/RyanAhmed911/HappyGut/tree/main/evals
All patients shown are simulated. HappyGut is not a medical device.
```

## 4. Before recording

- [ ] Live app runs `main`; `GROQ_API_KEY` set on Render; sign in as Nusrat works.
- [ ] `kacchi biryani, borhani` shows "Matched against our dish names directly, without AI" in "How this answer was made".
- [ ] The explanation shows a paper quote. If not, use a meal that does, and change the line.
- [ ] `/ask` answers the Bangla question with her own numbers.
- [ ] The GitHub Actions run on `main` shows the evaluation gate table (open the run → Summary).
- [ ] `/docs` shows the model router, Prompt Guard and the explanation cache as live (otherwise a key is missing on Render; cut that line).
- [ ] Langfuse shows a trace for a check you just made.
- [ ] Run `uv run python -m happygut_api.live_check` (in `services/api`) and fix anything it reports first.
- [ ] Every number on screen matches `claims.md` on recording day.
