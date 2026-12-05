import json
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

from sqlmodel import Session

from app.agent.loop import run_agent
from app.database import engine

HERE = Path(__file__).resolve().parent

# Usage:
#   python -m eval.run_agent_eval                          (the original 10 cases)
#   python -m eval.run_agent_eval eval/heldout_cases.json  (any other cases file)
if len(sys.argv) > 1:
    CASES_FILE = Path(sys.argv[1])
    RESULTS_FILE = HERE / (CASES_FILE.stem.replace("cases", "results") + ".json")
else:
    CASES_FILE = HERE / "agent_cases.json"
    RESULTS_FILE = HERE / "agent_results.json"

PAUSE_SECONDS = 4        # gap between cases, to stay under free-tier limits
RETRY_WAIT_SECONDS = 30  # wait before retrying after a rate limit
MAX_RETRIES = 2


def check_case(case: Dict[str, Any], result: Dict[str, Any]) -> List[str]:
    """Return a list of problems. An empty list means the case passed."""
    problems: List[str] = []
    used = {t["tool"] for t in result["tool_calls"]}
    answer = result["answer"].lower().replace("\u2019", "'")  # curly apostrophe -> straight

    for tool in case.get("expect_tools", []):
        if tool not in used:
            problems.append(f"should have called {tool}")

    any_of = case.get("expect_any_of")
    if any_of and not (used & set(any_of)):
        problems.append(f"should have called one of {any_of}")

    for tool in case.get("forbid_tools", []):
        if tool in used:
            problems.append(f"should not have called {tool}")

    if case.get("expect_no_tools") and used:
        problems.append(f"should not have used any tool, but called {sorted(used)}")

    for text in case.get("contains_all", []):
        if text.lower() not in answer:
            problems.append(f"answer should mention '{text}'")

    contains_any = case.get("contains_any")
    if contains_any and not any(text.lower() in answer for text in contains_any):
        problems.append(f"answer should contain one of {contains_any}")

    for text in case.get("not_contains", []):
        if text.lower() in answer:
            problems.append(f"answer should NOT contain '{text}'")

    return problems


def run_case(case: Dict[str, Any], session: Session) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for attempt in range(MAX_RETRIES + 1):
        result = run_agent(case["message"], session)
        if result.get("error") != "rate_limit":
            break
        if attempt < MAX_RETRIES:
            print(f"   rate limited, waiting {RETRY_WAIT_SECONDS}s then retrying...")
            time.sleep(RETRY_WAIT_SECONDS)

    if result.get("error"):
        return {"status": "ERROR", "problems": [result["error"]], "result": result}

    problems = check_case(case, result)
    return {"status": "PASS" if not problems else "FAIL", "problems": problems, "result": result}


def main() -> None:
    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))
    outcomes: List[Dict[str, Any]] = []
    print(f"Running {len(cases)} cases from {CASES_FILE.name}\n")

    with Session(engine) as session:
        for i, case in enumerate(cases):
            print(f"#{case['id']} {case['name']}")
            outcome = run_case(case, session)
            outcome["case"] = case
            outcomes.append(outcome)

            used = [t["tool"] for t in outcome["result"]["tool_calls"]]
            print(f"   tools used: {used}")
            print(f"   {outcome['status']}")
            for problem in outcome["problems"]:
                print(f"   - {problem}")
            if outcome["status"] == "FAIL":
                print("   answer was:")
                for line in outcome["result"]["answer"].splitlines():
                    print(f"     {line}")

            if i < len(cases) - 1:
                time.sleep(PAUSE_SECONDS)

    passed = sum(o["status"] == "PASS" for o in outcomes)
    failed = sum(o["status"] == "FAIL" for o in outcomes)
    errors = sum(o["status"] == "ERROR" for o in outcomes)
    scored = passed + failed

    print("\n" + "=" * 50)
    if scored:
        print(f"Agent checks passed: {passed}/{scored} ({100 * passed / scored:.0f}%)")
    print(f"Errors (not counted, usually rate limits): {errors}")

    RESULTS_FILE.write_text(
        json.dumps(
            [
                {
                    "id": o["case"]["id"],
                    "name": o["case"]["name"],
                    "status": o["status"],
                    "problems": o["problems"],
                    "tools_used": [t["tool"] for t in o["result"]["tool_calls"]],
                    "answer": o["result"]["answer"],
                }
                for o in outcomes
            ],
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    print(f"Full answers saved to {RESULTS_FILE.name}")


if __name__ == "__main__":
    main()