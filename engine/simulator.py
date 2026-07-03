"""
Live simulator — advances the clock through the day so the dashboard animates,
including the evening blackout and the battery buffer kicking in.

Usage:
    python simulator.py                      # 3s per sim-hour, loops the day
    python simulator.py --interval 2 --start 15
    python simulator.py --table reflux-data --region us-east-1

Run seed.py once first, then leave this running during your demo.
Press Ctrl+C to stop.
"""
import os
import json
import time
import argparse
import boto3

from reflux_engine import build_network


def to_item(pk, sk, data):
    return {"pk": pk, "sk": sk, "data": json.dumps(data)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", default=os.environ.get("REFLUX_TABLE", "reflux-data"))
    ap.add_argument("--region", default=os.environ.get("AWS_REGION", "us-east-1"))
    ap.add_argument("--interval", type=float, default=3.0, help="seconds per sim-hour")
    ap.add_argument("--start", type=int, default=0)
    args = ap.parse_args()

    ddb = boto3.resource("dynamodb", region_name=args.region)
    table = ddb.Table(args.table)
    stations, _ = build_network()

    print(f"Simulating on '{args.table}' ({args.region}) at {args.interval}s/hour. Ctrl+C to stop.")
    hour = args.start
    try:
        while True:
            with table.batch_writer() as bw:
                for s in stations:
                    s["current"] = s["plan"][hour]
                    bw.put_item(Item=to_item(f"STATION#{s['id']}", "STATE", s))
                bw.put_item(Item=to_item("CLOCK", "NOW", {"hour": hour}))
            statuses = ", ".join(f"{s['name'].split()[0]}:{s['current']['source']}" for s in stations)
            print(f"  hour {hour:>2}:00  ->  {statuses}")
            hour = (hour + 1) % 24
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
