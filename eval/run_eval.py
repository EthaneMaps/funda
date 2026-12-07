import json
from datetime import date
from pathlib import Path
from typing import Any, Dict, List

from app.matching import StudentInput, check_bursary
from app.models import Bursary

ROOT = Path(__file__).resolve().parent.parent
CASES_FILE = Path(__file__).resolve().parent / "cases.json"
CODES = ["IDC", "CSIR", "FUNZA", "SARB", "NSFAS"]


def code_for(name: str) -> str:
    """Short label for a bursary, so the cases file stays readable."""
    for code in CODES:
        if code in name.upper():
            return code
    return name


def load_bursaries() -> List[Bursary]:
    items = json.loads((Path(__file__).resolve().parent / "eval_bursaries.json").read_text(encoding="utf-8"))
    bursaries = []
    for i, item in enumerate(items, start=1):
        deadline = item.get("deadline")
        item["deadline"] = date.fromisoformat(deadline) if deadline else None
        bursaries.append(Bursary(id=i, **item))
    return bursaries


def run() -> Dict[str, Any]:
    bursaries = load_bursaries()
    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))

    exact = 0
    decisions_right = 0
    decisions_total = 0
    failures: List[Dict[str, Any]] = []

    for case in cases:
        today = date.fromisoformat(case["today"])
        student = StudentInput(**case["student"])

        got = {code_for(b.name) for b in bursaries if check_bursary(student, b, today).eligible}
        want = set(case["expected_eligible"])

        for b in bursaries:
            code = code_for(b.name)
            decisions_total += 1
            if (code in got) == (code in want):
                decisions_right += 1

        if got == want:
            exact += 1
        else:
            failures.append({
                "id": case["id"],
                "description": case["description"],
                "expected": sorted(want),
                "got": sorted(got),
            })

    return {
        "n_cases": len(cases),
        "exact": exact,
        "decisions_right": decisions_right,
        "decisions_total": decisions_total,
        "failures": failures,
    }


def main() -> None:
    result = run()
    n = result["n_cases"]
    print(f"Cases fully correct:  {result['exact']}/{n} ({100 * result['exact'] / n:.1f}%)")
    print(
        f"Single decisions:     {result['decisions_right']}/{result['decisions_total']} "
        f"({100 * result['decisions_right'] / result['decisions_total']:.1f}%)"
    )
    if result["failures"]:
        print("\nWrong answers:")
        for f in result["failures"]:
            print(f"  #{f['id']}: {f['description']}")
            print(f"      expected: {f['expected']}")
            print(f"      got:      {f['got']}")


if __name__ == "__main__":
    main()