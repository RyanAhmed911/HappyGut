# Portal: test credentials for judges

The portal asks for at least one login, one row per role or user type. HappyGut has three test accounts, one per patient type. Each holds sample data only.

> **Passwords are not in this repository.** Choose three throw-away passwords, set them as `TEST_PASSWORD_NUSRAT`, `TEST_PASSWORD_RAFI` and `TEST_PASSWORD_AYESHA` in Render's **Environment** variables (and in your local `.env`), and type the same values into the portal. The portal stores them in plain text and shows them to judges and event admins, so don't reuse a password from anywhere else.

| Role / user type | Username (email) | Password | What a judge sees |
|---|---|---|---|
| Patient: Crohn's disease, in remission | `nusrat@happygut.test` | *(yours)* | Four months of realistic records (portions, a few forgotten dishes, milk tea she wrongly blames). Onion and garlic adding up over the day, high-fat dishes and late nights are linked to her worse days; milk is not, despite her ticks. Kacchi biryani and masoor dal are likely triggers because of her own history. Walkthrough: [`../demo-nusrat.md`](../demo-nusrat.md). |
| Patient: ulcerative colitis, in a flare | `rafi@happygut.test` | *(yours)* | Four months of records, eight days into a flare. Verdicts are stricter in a flare; very spicy food is his personal trigger; the index is SCCAI instead of HBI. |
| New patient: Crohn's with a stricture | `ayesha@happygut.test` | *(yours)* | No records yet: the first-day experience. The stricture safety rule already applies (leafy greens, seeds and nuts are likely triggers), and patterns appear after two weeks of diaries. |

**Suggested note for the portal's description field:**
"Sign in at the live link with any account below. Each is a different patient type with sample data. Try: Check a meal (type `kacchi biryani, borhani, firni`), fill in tonight's diary, open My patterns and My Gut, and switch on 'stricture' under Settings → Health profile to see verdicts change. Settings → Restore original records (then Yes, restore) puts an account back as it was."

## Good to know
- Several judges can use the same account at once; they share its records. **Settings → Restore original records** resets one account. The live app uses `STORAGE=postgres` (Supabase), so the accounts are seeded once and keep what judges entered across restarts. Their sample history moves forward every day, so it always ends yesterday; what a judge entered keeps its date.
- Eight wrong passwords in five minutes lock that email for five minutes *for the person typing them*, so a stranger can't lock the judges out (100 wrong passwords from anywhere lock it for everyone, to slow guessing).
- Use long random passwords (12 characters or more; the backend warns at start-up about shorter ones). Generate one with `python -c "import secrets;print(secrets.token_urlsafe(12))"`.
- Meal checks and Ask HappyGut allow 60 an hour per person and device and 300 per account, so one visitor can't use up the free AI quotas. Danger-sign messages are never limited.
- Set `SESSION_SECRET` on Render so a restart doesn't sign everyone out.
- Render's free service sleeps after 15 idle minutes; records are kept in Postgres, but the first request takes about a minute. A free uptime ping to `/v1/health` keeps it awake either way.
