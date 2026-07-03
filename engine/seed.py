"""
Seed DynamoDB with REFLUX data.

Usage:
    python seed.py                 # uses table "reflux-data" in your default region
    python seed.py --table reflux-data --region us-east-1
"""
import os
import json
import argparse
import boto3

from reflux_engine import build_network


def to_item(pk, sk, data):
    return {"pk": pk, "sk": sk, "data": json.dumps(data)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", default=os.environ.get("REFLUX_TABLE", "reflux-data"))
    ap.add_argument("--region", default=os.environ.get("AWS_REGION", "us-east-1"))
    ap.add_argument("--hour", type=int, default=0, help="initial sim hour")
    args = ap.parse_args()

    ddb = boto3.resource("dynamodb", region_name=args.region)
    table = ddb.Table(args.table)

    stations, comparison = build_network()

    with table.batch_writer() as bw:
        for s in stations:
            s["current"] = s["plan"][args.hour]
            bw.put_item(Item=to_item(f"STATION#{s['id']}", "STATE", s))
        bw.put_item(Item=to_item("NETWORK", "COMPARISON", comparison))
        bw.put_item(Item=to_item("CLOCK", "NOW", {"hour": args.hour}))

    print(f"Seeded {len(stations)} stations + comparison + clock into '{args.table}' ({args.region}).")
    print(f"Network: saving N{comparison['cost_saved']:.0f}/day "
          f"({comparison['savings_pct']}%), uptime {comparison['reflux_uptime']}% "
          f"vs {comparison['baseline_uptime']}%.")


if __name__ == "__main__":
    main()
