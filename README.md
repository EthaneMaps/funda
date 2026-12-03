
# Funda

![Tests](https://github.com/EthaneMaps/funda/actions/workflows/ci.yml/badge.svg)

An AI agent that helps South African students find, track, and apply for bursaries.

## Status

Work in progress. Currently working:

- Bursary database loaded from a hand-verified dataset
- Matching engine that checks field of study, marks, province, financial need and deadline, and explains every decision
- Automated tests

## Run it locally

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m app.seed
uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000/docs

## Run the tests

```
python -m pytest
```

## Design decisions

- **Matric and varsity marks are stored separately**, because bursaries check different ones.
- **Bursary data is entered from official sources and verified by a human.** The AI extraction step will be compared against this verified set.
- **Every match comes with reasons**, so students can see why they were accepted or rejected.