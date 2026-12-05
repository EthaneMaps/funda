# Funda

![Tests](https://github.com/EthaneMaps/funda/actions/workflows/ci.yml/badge.svg)

**Live demo: https://funda-se09.onrender.com/**

(The demo runs on a free server that sleeps when nobody is using it, so the first visit can take up to a minute to load.)

An AI agent that helps South African students find bursaries they actually qualify for.

Bursary information is scattered across dozens of websites, deadlines are easy to miss, and every provider has different rules. Funda keeps the bursaries in one database, checks a student's profile against each one, and explains every yes and no in plain language.

## What you can do on the site

- **Quick check:** fill in your field of study, province, year, average and whether you need financial support. You get two lists, bursaries you qualify for and bursaries you do not, with the reasons. This uses no AI, so it is instant and always available.
- **Ask Funda:** chat with the AI agent, for example "What bursaries close soon?" or "I'm a 2nd year Education student in Gauteng, what can I apply for?".

## How it works

```mermaid
flowchart LR
    S[Student question] --> A[Agent loop]
    A <--> L[LLM]
    A --> T[Tools]
    T --> M[Matching engine]
    T --> D[(Bursary database)]
```

The AI decides **which tool to call**. The tools do the actual work in ordinary, tested code:

| Tool | What it does |
|------|--------------|
| `list_bursaries` | Returns every bursary with its requirements and open/closed status |
| `find_matches` | Checks a student against every bursary and returns two lists: bursaries they qualify for, and bursaries they do not (with# Funda

![Tests](https://github.com/EthaneMaps/funda/actions/workflows/ci.yml/badge.svg)

**Live demo: https://funda-se09.onrender.com/**

(The demo runs on a free server that sleeps when nobody is using it, so the first visit can take up to a minute to load.)

An AI agent that helps South African students find bursaries they actually qualify for.

Bursary information is scattered across dozens of websites, deadlines are easy to miss, and every provider has different rules. Funda keeps the bursaries in one database, checks a student's profile against each one, and explains every yes and no in plain language.

## What you can do on the site

- **Quick check:** fill in your field of study, province, year, average and whether you need financial support. You get two lists, bursaries you qualify for and bursaries you do not, with the reasons. This uses no AI, so it is instant and always available.
- **Ask Funda:** chat with the AI agent, for example "What bursaries close soon?" or "I'm a 2nd year Education student in Gauteng, what can I apply for?".

## How it works

```mermaid
flowchart LR
    S[Student question] --> A[Agent loop]
    A <--> L[LLM]
    A --> T[Tools]
    T --> M[Matching engine]
    T --> D[(Bursary database)]
```

The AI decides **which tool to call**. The tools do the actual work in ordinary, tested code:

| Tool | What it does |
|------|--------------|
| `list_bursaries` | Returns every bursary with its requirements and open/closed status |
| `find_matches` | Checks a student against every bursary and returns two lists: bursaries they qualify for, and bursaries they do not (with reasons) |
| `get_upcoming_deadlines` | Lists every open bursary, soonest first, and separately lists bursaries whose deadline is unknown |

**Stack:** Python 3.12, FastAPI, SQLModel with SQLite, a plain HTML and JavaScript page, any OpenAI-compatible LLM API (currently `openai/gpt-oss-120b` on Groq's free tier), pytest, GitHub Actions, and Render for hosting.

## Design decisions

- **Rules live in code, not in the AI.** Eligibility checks, deadline status (open, closed, no deadline recorded), the split into "qualify" and "do not qualify", and which bursaries count as open are all computed by tested Python. Language models are unreliable at date arithmetic and at remembering requirements, so the model only chooses tools and explains results.
- **Every result comes with reasons**, so a student can see exactly why they were accepted or rejected.
- **Matric and university marks are stored separately**, because bursaries check different ones.
- **Bursary data is entered from official sources and verified by a human**, not scraped and trusted blindly.
- **The LLM provider is swappable.** The agent talks to any OpenAI-compatible API, so switching provider is a change to environment variables only.
- **The public chat is protected.** Visitors can use the chat without logging in, and each message uses a limited free AI quota. The server allows 5 messages per minute per visitor and a cap on total chats per day (both configurable), rejects messages over 500 characters, keeps only the last 10 turns of history, and accepts only `user` and `assistant` roles in that history so a visitor cannot inject instructions as a system message. The quick check form needs no limit because it uses no AI.
- **The server loads the bursary data on every start**, so it works on free hosting where the disk is wiped when the service restarts.
- **Text from the AI is displayed safely.** The page builds elements with `textContent` and only turns bold, italic and `https` links into formatting, instead of inserting HTML.

## Evaluation

There are two separate evaluations, because they measure different things.

### 1. Matching engine (plain code, no AI)

`eval/cases.json` holds 22 test students whose correct bursary matches were worked out by hand from each bursary's published rules. `python -m eval.run_eval` scores the matching engine against them.

| Measure | Result |
|---------|--------|
| Students with every bursary decision correct | 22 / 22 |
| Individual yes/no decisions correct | 110 / 110 |

One case (#19) was written to expose a known gap: the SARB bursary is for first-year students only, but the database had no way to say so, so a second-year student would have been wrongly matched. Adding an `eligible_years` field to the data model closed the gap, and the case stays in the suite as a regression test. CI fails if this accuracy drops below 90%.

### 2. The AI agent

Each case is a conversation. The script checks which tools the agent called and whether its answer contains or avoids certain text. A language model gives different answers on different runs, so scores vary.

**Round 1: development set** (`eval/agent_cases.json`, 10 cases). Failures on this set were used to improve the agent's instructions.

| Version | Run 1 | Run 2 | Run 3 |
|---------|-------|-------|-------|
| Before prompt fixes | 10/10 | 8/10 | 9/10 |
| After prompt fixes | 10/10 | 10/10 | 10/10 |

Failures found before the fix: asking whether an average was a matric or university mark when it did not matter (#7), asking for year of study before searching (#10), and writing a fake entry for the Sasol bursary, which is not in the database (#9). Because the fixes were written after seeing these cases fail, the "after" scores show the known failures are gone, not that the agent is reliable in general.

**Round 2: held-out set** (`eval/heldout_cases.json`, 6 cases). Written after the Round 1 fixes and run once, with nothing changed beforehand. The script scored it **6/6**.

Reading the saved answers afterwards showed the score was misleading. The keyword checks passed answers that still contained real mistakes:

- Every result was introduced as "bursaries that match your profile", including closed bursaries and ones the student did not qualify for.
- The SARB bursary was described as having a field criterion that was met when it was not.
- The agent added facts that are not in the data, such as how often a provider reopens applications and which option is "strong".
- Answers used wide tables that are hard to read on a phone.

**Round 3: fix and re-test** (`eval/stricter_cases.json`, 6 cases). The model had been deciding what counts as a match, which broke the "rules live in code" principle. `find_matches` now returns two lists computed in code, and the agent's instructions were tightened (no tables, no claims beyond the tool output). The same six questions were re-run with extra checks aimed at the mistakes above, three times:

| Run 1 | Run 2 | Run 3 |
|-------|-------|-------|
| 6/6 | 6/6 | 5/6 |

I read the answers from the last run. The mistakes listed above were gone. The one failure in run 3 was a flaw in my check, which rejected a correct answer ("I don't have the exact monthly amount"). The check was widened afterwards. The run 3 score is reported as it happened.

**Found after deployment.** Asked "What bursaries close soon?" on the live site, the agent said nothing was closing within 30 days and left out Funza Lushaka, the only open bursary. The model had chosen the 30-day window itself and had also described a bursary with no recorded deadline as "open". The tool now takes no window at all: it returns every open bursary with its days left, and lists bursaries with unknown deadlines separately with a note that they are not confirmed open. This was fixed and checked by hand on the live site. It is not yet covered by an automated agent test.

**Caveats on these numbers:**

- The Round 2 and Round 3 cases drove fixes, so they are development cases. Funda has not yet been tested on unseen cases since those fixes.
- Six cases and three runs is a small sample.
- The checks are keyword-based. A correct answer worded unexpectedly can fail, and a poor answer can pass, so the saved answers (`eval/*_results.json`) should be read, not just counted.
- This evaluation calls the LLM, so it is not part of CI and uses free-tier quota.
- Some expected answers depend on today's date, because Funza Lushaka closes on 31 January 2027.

## Run it locally

Requires Python 3.12.

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Add your key to `.env`. Any OpenAI-compatible provider works. Free tiers are enough for development. The bursary database is created and filled automatically when the app starts.

```
uvicorn app.main:app --reload                              # run the site at http://127.0.0.1:8000
python -m app.agent.loop                                   # chat with the agent in the terminal
python -m pytest                                           # run the tests
python -m eval.run_eval                                    # score the matching engine
python -m eval.run_agent_eval                              # score the AI agent, round 1 cases
python -m eval.run_agent_eval eval/heldout_cases.json      # round 2 cases
python -m eval.run_agent_eval eval/stricter_cases.json     # round 3 cases
```

## Deployment

The live demo runs as a free Render web service connected to this repository, and redeploys on every push to `main`.

- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Health check path: `/health`
- Environment variables (set in the Render dashboard, never in the repository): `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL`, `PYTHON_VERSION`

## Known limitations

- **"Qualifies" means "passes the rules Funda has encoded".** Funda checks field of study, average, province, year of study, financial need and deadline. It does not check conditions such as full-time study or being unemployed (CSIR), age under 30 or provisional university acceptance (SARB), or work-back obligations. Students should always read the provider's own requirements before applying.
- **The free demo is limited.** The server sleeps after 15 minutes without visitors, so the first page load is slow. The chat has a daily cap, after which only the quick check works until the next day.
- **Rate limiting is in memory.** It resets when the server restarts, and the per-visitor limit depends on the visitor address the hosting proxy reports, so the daily cap is the real protection.
- **Chat messages are sent to a third-party AI provider.** The page warns visitors not to share personal details. Nothing is stored by Funda, but the provider's own data terms apply.
- **The agent evaluation is small and has no truly unseen cases yet.** See the caveats above.
- **Only 5 bursaries.** Adding more is the next data task.
- **Deadlines go stale.** Bursaries repeat every year, so stored dates need updating each cycle. The app never shows a closed bursary as open, but it cannot know the next intake date.
- **Some data needs re-checking.** The SARB list of funded fields is an assumption because the official document gives no fixed list. NSFAS details came from a secondary source, and the CSIR page gives no closing date.
- **Field-of-study matching is loose.** It matches by substring, so a student who types "Science" would match several unrelated fields.
- **Free-tier models make mistakes.** The code decides eligibility, but the model can still phrase things badly.

## Roadmap

- A fresh set of unseen agent evaluation cases, with stricter answer checks and a test for the deadlines question
- Check more of each bursary's conditions in code
- More bursaries, and a review step for AI-extracted bursary data
- Email reminders for deadlines, then WhatsApp if the project gets real users

## Licence

MIT