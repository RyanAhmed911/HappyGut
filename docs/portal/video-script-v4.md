# The finals video (v4, 13 Dec 2026): written for AI judges first

**Owner:** Nusayba (voice and edit), Raiyan (screen recording). **Upload by 14 Dec**, then put the link in the portal.

**What changed from v3** ([`video-script.md`](video-script.md), 19 Nov): the first judges are three AI models. They read the **transcript** and the **on-screen text**, score whether each challenge was met, and rate the innovation from 1 to 5. Something shown but never named may score nothing. So in v4, each technical claim is **said, shown and captioned at the same moment**, in the judges' own words: AI-native, guardrails, AI evaluation, token optimization, model routing, contextual RAG, AI-DLC, MCP. Keep Nusrat's plate story from v3 for the human judges.

**Rules:**
- Only show what works on the live link today.
- Every number comes from [`claims.md`](claims.md).
- Say "simulated" whenever Nusrat or the cohort appears.
- Never say "safe", "caused", "clinically validated" or "AI decides".

## 1. Script (180 seconds, five segments)

About 420 words at ~2.4 words a second. Captions go in the lower third, white on dark green. Put a small segment label in the top corner.

| Time | Screen | Say | On-screen caption |
|---|---|---|---|
| **0:00–0:25 Problem** | A Bangladeshi wedding plate; Nusrat (simulated) hesitating | "Nusrat has Crohn's disease. There's no cure, and what triggers a flare is different for every patient. In a survey of 255 British South Asians with IBD, 89% avoided foods to prevent a flare, but people's own food blame is often wrong. In Bangladesh, most patients have no dietitian and no app in their language." | "IBD triggers are personal. Guessing is often wrong." (source in small grey: Crooks 2022; Pearson 1983) |
| **0:25–0:55 Solution** | App home screen in Bangla, then the one-line flow | "HappyGut is an AI-native companion in Bangla and English. Its core idea: **AI perceives and explains, a tested engine decides.** A chatbot guesses; HappyGut reads the plate, computes the verdict with cited rules, and learns *her* triggers from her own diary. That's what's new: personal, measured, and unable to call a food 'safe'." | "Disruptive: AI perceives and explains, a tested engine decides" |
| **0:55–1:15 Demo 1: meal check** | Type `kacchi biryani, borhani` → verdict → open "How this answer was made" | "She types her lunch. Both names are known dishes, so **no model is needed to read them: zero tokens.** The verdict comes from the engine. A second model, chosen by our **model router**, explains it and quotes one sentence from a research paper." | "Model routing · read locally: 0 tokens · verdict: engine, no AI" |
| **1:15–1:30 Demo 2: RAG** | Tap the paper quote card | "That quote comes from **contextual hybrid retrieval**: 30 open-licence papers, split by section, each passage with an AI-written context header, searched by keywords and embeddings together." | "Contextual hybrid RAG: 30 CC BY papers · 842 passages · answer in top 5 for 82% of the app's questions" |
| **1:30–1:45 Demo 3: Ask HappyGut** | `/ask` in Bangla: "গতকাল আমার শরীর খারাপ ছিল কেন?" | "She asks in Bangla why yesterday was bad. The assistant picks a tool, reads her own diary, and answers with her numbers, not from its memory." | "Tool-using agent · her diary, not model memory" |
| **1:45–1:55 Demo 4: guardrails** | Type a danger sign (heavy bleeding) → red-flag screen | "And when she types a danger sign, all food advice stops. Rules catch it before any AI runs." | "Guardrails: danger signs → doctor, no AI" |
| **1:55–2:30 AI approach: how we know it works** | Quick cuts: `evals/GUARDRAILS.md` runs table → GitHub Actions job summary with the gate table → `evals/TOKENS.md` → `docs/aidlc.md` learning log | "We measure every AI part before we claim it. We **red-teamed** the app with 32 attacks in Bangla and English. The first run stopped 30; we fixed the two that got through. Every push to GitHub runs our **AI evaluation gate**: red flags, guardrails, retrieval and pattern-finding, with pass marks, and a drop fails the build. We count **tokens** on every answer: a typed meal check uses about 3,200 tokens. We built it with an **AI-DLC**: specs, Claude Code, one reviewed pull request per step, and a learning log of everything the AI got wrong." | "Red team: 30/32 first run → fixed" · "AI evaluation gate in CI" · "~3,200 tokens per check" · "AI-DLC + vibe coding with Claude Code" |
| **2:30–3:00 Impact and next** | `/about/ai` page → Settings "Your data" → team on screen | "Everything is open on our AI transparency page, in Bangla and English, and her data is hers to download or delete, under Bangladesh's 2025 data ordinance. HappyGut Plus costs 149 taka a month; safety stays free. Next: a pilot with a Dhaka clinic and a clinician review. Today every patient you saw is simulated. We're HappyGut." | "BDT 149/month · safety free · pilot next · all patients shown are simulated" |

**If the finals allow more than 180 seconds,** lengthen the AI-approach segment. Show the MCP servers and the router benchmark there, not more demo.

## 2. Words the transcript must contain

Tick each after the edit. Read the auto-transcript on YouTube to check.

- [ ] AI-native · disruptive
- [ ] model router / model routing
- [ ] contextual (hybrid) retrieval / RAG
- [ ] tool-using agent (Ask HappyGut)
- [ ] guardrails · red team / red-teamed
- [ ] AI evaluation · evaluation gate
- [ ] tokens
- [ ] AI-DLC · Claude Code (vibe coding)
- [ ] Bangla · privacy / data ordinance
- [ ] simulated

## 3. Captions and description

1. **Upload our own captions** (an `.srt` file made from the "Say" column). Don't rely on auto-captions: they mangle "RAG", "AI-DLC" and every Bangla line. Add Bangla captions for the Bangla lines.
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
1:55 How we know it works: red team, AI evaluation gate in CI, tokens, AI-DLC
2:30 Impact, price, privacy, next steps

Live app: https://happygut-web.vercel.app (test accounts with simulated patients)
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
- [ ] Every number on screen matches `claims.md` on recording day.
