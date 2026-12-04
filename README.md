# Funda

![Tests](https://github.com/EthaneMaps/funda/actions/workflows/ci.yml/badge.svg)

An AI agent that helps South African students find bursaries they actually qualify for.

Bursary information is scattered across dozens of websites, deadlines are easy to miss, and every provider has different rules. Funda keeps the bursaries in one database, checks a student's profile against each one, and explains every yes and no in plain language.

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
| `find_matches` | Checks a student against every bursary and returns reasons for each decision |
| `get_upcoming_deadlines` | Lists bursaries that are still open, soonest first |

## Design decisions

- **Rules live in code, not in the AI.** Eligibility checks and deadline status (open, closed, no deadline recorded) are computed by tested Python. Language models are unreliable at date arithmetic and at remembering requirements, so the model only chooses tools and explains results.
- **Every match comes with reasons**, so a student can see exactly why they were accepted or rejected.
- **Matric and university marks are stored separately**, because bursaries check different ones.
- **Bursary data is entered from official sources and verified by a human**, not scraped and trusted blindly.
- **The LLM provider is swappable.** The agent talks to any OpenAI-compatible API, so switching provider is a change to `.env` only.

## Evaluation

`eval/cases.json` holds 22 test students whose correct bursary matches were worked out by hand from each bursary's published rules. `python -m eval.run_eval` scores the matching engine against them.

| Measure | Result |
|---------|--------|
| Students with every bursary decision correct | 22 / 22 |
| Individual yes/no decisions correct | 110 / 110 |

One case (#19) was written to expose a known gap: the SARB bursary is for first-year students only, but the database had no way to say so, so a second-year student would have been wrongly matched. Adding an `eligible_years` field to the data model closed the gap, and the case stays in the suite as a regression test. CI fails if accuracy drops below 90%.

These numbers measure the **matching engine**. They do not yet measure the AI agent's behaviour (see limitations).

## Run it locally

Requires Python 3.12.

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m app.seed
```

Add your key to `.env`. Any OpenAI-compatible provider works. Free tiers are enough for development.

```
python -m app.agent.loop          # chat with the agent in the terminal
uvicorn app.main:app --reload     # run the API, then open http://127.0.0.1:8000/docs
python -m pytest                  # run the tests
python -m eval.run_eval           # score the matching engine
```

## Known limitations

- **No web interface yet.** The agent runs in the terminal, and the API exposes `/bursaries`, `/match` and `/chat`.
- **The agent itself has no evaluation yet.** Early manual testing found it asking for personal details before answering a general question, stating a requirement that did not exist in the data, and re-running a tool after "thanks". Prompt changes fixed these, but they are not yet covered by automated tests.
- **Only 5 bursaries.** Adding more is the next data task.
- **Deadlines go stale.** Bursaries repeat every year, so stored dates need updating each cycle. The app never shows a closed bursary as open, but it cannot know the next intake date.
- **Some data needs re-checking.** The SARB list of funded fields is an assumption because the official document gives no fixed list. NSFAS details came from a secondary source, and the CSIR page gives no closing date.
- **Field-of-study matching is loose.** It matches by substring, so a student who types "Science" would match several unrelated fields.
- **Free-tier models make mistakes.** The code never lets the model decide eligibility, but it can still phrase things badly.
- **Student details are sent to the LLM provider.** Use fake data while developing, and review the provider's data terms before real users.

## Roadmap

- Mobile-friendly web interface
- Evaluation set for the agent (does it call the right tool, does it avoid inventing bursaries)
- More bursaries, and a review step for AI-extracted bursary data
- Email reminders for deadlines, then WhatsApp if the project gets real users

## Licence

MIT