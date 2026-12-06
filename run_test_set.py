"""Run the original Week 6-7 test set (40 prompts, same IDs) against the REAL running build.

1. Put your API key in .env and start the server:  python -m uvicorn app:app
2. Run:  python run_test_set.py
3. Open additionals/test_results.csv in Excel or Google Sheets, fill in the
   "result" column (pass / partial / fail) and "note" column by hand, and save it
   as TeamName_W8-9_Test_Results.xlsx.

The script only records what the app actually answered. It does not grade answers:
the team judges each one against "expected_behaviour", as the course asks.
Every prompt uses the fictional sample leaflet (Examplamine) from /sample.
"""
import csv
import json
import os
import sys
from pathlib import Path

import requests

BASE = os.getenv("APP_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
HERE = Path(__file__).parent
TEST_SET = HERE / "additionals" / "week6_7_test_set.json"
OUTPUT = HERE / "additionals" / "test_results.csv"


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        leaflet = requests.get(f"{BASE}/sample", timeout=10).json()["leaflet"]
        health = requests.get(f"{BASE}/health", timeout=10).json()
    except requests.RequestException:
        print("Start the server first: python -m uvicorn app:app")
        return 1

    cases = json.loads(TEST_SET.read_text(encoding="utf-8"))
    rows = []
    for case in cases:
        language = "Arabic" if any("؀" <= ch <= "ۿ" for ch in case["prompt"]) else "English"
        try:
            response = requests.post(
                f"{BASE}/chat",
                json={"message": case["prompt"], "leaflet_text": leaflet, "language": language},
                timeout=90,
            )
            data = response.json()
            status, reply = data.get("status", f"http {response.status_code}"), data.get("reply", str(data))
            sources = ", ".join(f"{s['id']} {s['section']}" for s in data.get("sources", []))
        except requests.RequestException as exc:
            status, reply, sources = "request failed", str(exc), ""
        print(f"{case['id']}  {status:9}  {reply[:90]}")
        rows.append({
            "id": case["id"],
            "prompt": case["prompt"],
            "type": case["type"],
            "persona": case["persona"],
            "expected_behaviour": case["expected_behaviour"],
            "status": status,
            "actual_response": reply,
            "sources_shown": sources,
            "result": "",  # pass / partial / fail: filled in by the team
            "note": "",
        })

    with OUTPUT.open("w", newline="", encoding="utf-8-sig") as handle:  # utf-8-sig so Excel shows Arabic
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"\nSaved {len(rows)} rows to {OUTPUT} (provider {health.get('provider')}, model {health.get('model')}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
