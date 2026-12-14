"""Compare models on extraction and change detection.  Run: python -m evals.run"""
import asyncio
import csv
import json
import re
import statistics
import time
from pathlib import Path

from scope import config
from scope.agents import Team
from scope.llm import LLM
from scope.schemas import Narrative, Requirement, Version

HERE = Path(__file__).parent
MODELS = ["claude-haiku-5-5", "claude-sonnet-5-5"]


async def check(team: Team, case: dict) -> tuple[bool, str]:
    if "baseline" in case:
        reqs = [Requirement(id=f"REQ-{n:03d}", description=d, quote="", certainty="confirmed",
                            priority="must") for n, d in enumerate(case["baseline"], 1)]
        blank = Narrative(objective="", current_problem="", proposed_solution="", exclusions=[],
                          dependencies=[], client_responsibilities=[], risks=[])
        base = Version(number=1, meeting="A", requirements=reqs, constraints=[],
                       open_questions=[], narrative=blank)
        items = (await team.compare(base, case["text"])).items
        got = {i.baseline_id: i.change for i in items if i.baseline_id}
        added = sum(i.change == "added" for i in items)
        ok = all(added == v if k == "added" else got.get(k) == v for k, v in case["changes"].items())
        return ok and ("added" in case["changes"] or added == 0), f"{got} added={added}"
    found = (await team.analyse(case["text"])).requirements
    text = " ".join(r.description.lower() for r in found)
    ok = all(re.search(rf"\b{re.escape(word)}", text) for word in case["expect"])
    if case.get("none"):
        ok = not found
    if case.get("unclear"):
        ok = ok and any(r.certainty == "unclear" for r in found)
    return ok, "; ".join(f"{r.description} [{r.certainty}]" for r in found)


async def main() -> None:
    cases = json.loads((HERE / "cases.json").read_text())
    rows = []
    for model in MODELS:
        config.FAST_MODEL = config.MAIN_MODEL = model
        llm = LLM()
        team = Team(llm)
        for case in cases:
            before, started = llm.total_cost, time.perf_counter()
            try:
                passed, output = await check(team, case)
            except Exception as error:
                passed, output = False, f"ERROR {error}"
            rows.append({"case": case["id"], "model": model, "passed": passed,
                         "latency_ms": round((time.perf_counter() - started) * 1000),
                         "cost_usd": llm.total_cost - before, "output": output})
            print(case["id"], model, "PASS" if passed else "FAIL")
        mine = [r for r in rows if r["model"] == model]
        print(f"{model}: {sum(r['passed'] for r in mine)}/{len(mine)}, median "
              f"{statistics.median(r['latency_ms'] for r in mine):.0f} ms, "
              f"${llm.total_cost / len(mine):.5f} per case")
    with (HERE / "results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    asyncio.run(main())
