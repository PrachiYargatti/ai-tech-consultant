"""Compare models on the same cases.  Run from task1-knowledge-brain:  python -m evals.run"""
import argparse
import asyncio
import csv
import json
import statistics
import time
from pathlib import Path

from kb.answer import answer_question
from kb.llm import LLM
from kb.store import Store

HERE = Path(__file__).parent


async def main(models: list[str]) -> None:
    cases = json.loads((HERE / "cases.json").read_text())
    store, llm = Store(), LLM()
    if not store.query("SELECT 1 FROM chunks LIMIT 1"):
        raise SystemExit("The knowledge base is empty. Run the crawler first.")
    rows = []
    for model in models:
        for case in cases:
            llm.log_path = HERE / "usage.jsonl"
            before = llm.log_path.stat().st_size if llm.log_path.exists() else 0
            started = time.perf_counter()
            error, result = "", None
            try:
                result = await answer_question(store, llm, case["question"], model,
                                               create_escalation=False)
            except Exception as exc:
                error = str(exc)
            latency = round((time.perf_counter() - started) * 1000)
            cost = 0.0
            if llm.log_path.exists():
                with llm.log_path.open() as handle:
                    handle.seek(before)
                    cost = sum(json.loads(line)["cost_usd"] for line in handle)
            answered = bool(result and result.status == "answered")
            cited = not case["expect_source"] or bool(
                result and any(case["expect_source"] in s.url for s in result.sources))
            passed = not error and answered == case["answerable"] and (cited or not answered)
            rows.append({"case": case["id"], "model": model, "passed": passed,
                         "answered": answered, "latency_ms": latency, "cost_usd": cost,
                         "answer": result.answer if result else "", "error": error})
            print(case["id"], model, "PASS" if passed else "FAIL", latency, "ms")
    with (HERE / "results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for model in models:
        mine = [r for r in rows if r["model"] == model]
        print(f"\n{model}: {sum(r['passed'] for r in mine)}/{len(mine)} passed, median "
              f"{statistics.median(r['latency_ms'] for r in mine):.0f} ms, "
              f"${sum(r['cost_usd'] for r in mine) / len(mine):.5f} per question")
    print("\nRead the answers in evals/results.csv: a pass here does not prove the text is correct.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", default=["claude-haiku-5-5", "claude-sonnet-5-5"])
    asyncio.run(main(parser.parse_args().models))
