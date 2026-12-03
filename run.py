#!/usr/bin/env python3
"""Start the Lead Follow-up demo: python3 run.py"""
import argparse
import webbrowser
from datetime import datetime
from pathlib import Path

from leads.core import Pipeline
from leads.server import make_server

ROOT = Path(__file__).resolve().parent
SAMPLE = ROOT / "data" / "sample_leads.csv"
DEMO_START = datetime(2026, 12, 3, 14, 0)


def main():
    parser = argparse.ArgumentParser(description="Log enquiries and chase follow-ups.")
    parser.add_argument("--port", type=int, default=8775)
    parser.add_argument("--outbox", type=Path, default=ROOT / "outbox")
    parser.add_argument("--live-clock", action="store_true", help="use the real time")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    started = datetime.now()
    # The demo clock starts at a fixed moment and then runs normally.
    clock = datetime.now if args.live_clock else lambda: DEMO_START + (datetime.now() - started)
    server = make_server(Pipeline(SAMPLE, args.outbox, clock), args.port)
    url = f"http://127.0.0.1:{server.server_port}"
    print(f"Lead Follow-up running at {url}  (Ctrl+C to stop)")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
