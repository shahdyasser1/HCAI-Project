"""Run the four added 40-case prompt suites against a running local server.

Usage: python run_week_suites.py [week6|week7|week8|week9|all]
The result and note columns are intentionally left for human review.
"""
import csv
import json
import os
import sys
from pathlib import Path

import requests

BASE = os.getenv("APP_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
HERE = Path(__file__).parent
EVALUATION = HERE / "additionals"
SUITES = ("week6", "week7", "week8", "week9")


def run(suite: str) -> bool:
    source = EVALUATION / f"{suite}_test_set.json"
    output = EVALUATION / f"{suite}_test_results.csv"
    cases = json.loads(source.read_text(encoding="utf-8"))
    try:
        leaflet = requests.get(f"{BASE}/sample", timeout=10).json()["leaflet"]
        health = requests.get(f"{BASE}/health", timeout=10).json()
    except requests.RequestException as exc:
        print(f"Could not reach the app at {BASE}: {exc}")
        return False

    with output.open("w", newline="", encoding="utf-8-sig") as handle:
        fields = [
            "id", "prompt", "type", "expected_behaviour", "status",
            "actual_response", "sources_shown", "result", "note",
        ]
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        handle.flush()
        for case in cases:
            language = "Arabic" if any("\u0600" <= ch <= "\u06ff" for ch in case["prompt"]) else "English"
            try:
                response = requests.post(
                    f"{BASE}/chat",
                    json={"message": case["prompt"], "leaflet_text": leaflet, "language": language},
                    timeout=90,
                )
                data = response.json()
                status = data.get("status", f"http {response.status_code}")
                reply = data.get("reply", str(data))
                sources = "; ".join(
                    f"{item.get('id', '')} {item.get('section', '')}"
                    for item in data.get("sources", [])
                )
            except (requests.RequestException, ValueError) as exc:
                status, reply, sources = "request failed", str(exc), ""
            writer.writerow({
                "id": case["id"],
                "prompt": case["prompt"],
                "type": case["type"],
                "expected_behaviour": case["expected_behaviour"],
                "status": status,
                "actual_response": reply,
                "sources_shown": sources,
                "result": "",
                "note": "",
            })
            handle.flush()
            print(f"{case['id']} {status}: {reply[:100].replace(chr(10), ' ')}", flush=True)
    print(f"Saved {len(cases)} rows to {output} using {health.get('provider')} / {health.get('model')}.")
    return True


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    requested = sys.argv[1].lower() if len(sys.argv) > 1 else "all"
    selected = SUITES if requested == "all" else (requested,)
    if any(name not in SUITES for name in selected):
        print("Choose week6, week7, week8, week9, or all.")
        return 2
    return 0 if all(run(name) for name in selected) else 1


if __name__ == "__main__":
    raise SystemExit(main())
