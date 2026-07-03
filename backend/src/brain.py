"""REFLUX brain. Runs the simulation + optimizer and writes results to DynamoDB.

Invoke manually once to seed:
    aws lambda invoke --function-name reflux-brain out.json
Also runs on an EventBridge schedule to keep data fresh.
"""
import os, json, boto3
import common

TABLE = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])


def _put(sk, payload):
    TABLE.put_item(Item={"pk": "DATA", "sk": sk, "payload": json.dumps(payload)})


def handler(event, context):
    snap = common.build_snapshot()
    _put("STATIONS", {"current_hour": snap["current_hour"], "stations": snap["stations"]})
    _put("COMPARISON", snap["comparison"])
    for plan in snap["plans"]:
        _put(f"PLAN#{plan['station_id']}", plan)
    return {"statusCode": 200, "body": json.dumps({"seeded": len(snap["plans"]) + 2})}
