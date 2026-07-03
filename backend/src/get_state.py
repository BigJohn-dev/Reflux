"""GET /state -> { stations: [...], comparison: {...}, hour: int }"""
import os
import json
import boto3

TABLE = os.environ.get("TABLE_NAME", "reflux-data")
ddb = boto3.resource("dynamodb")
table = ddb.Table(TABLE)

CORS = {
    "Content-Type": "application/json",
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "*",
    "Access-Control-Allow-Methods": "GET,OPTIONS",
}


def handler(event, context):
    try:
        items = table.scan().get("Items", [])
        stations, comparison, hour = [], {}, 0
        for it in items:
            data = json.loads(it.get("data", "{}"))
            if it["pk"].startswith("STATION#"):
                stations.append(data)
            elif it["pk"] == "NETWORK":
                comparison = data
            elif it["pk"] == "CLOCK":
                hour = data.get("hour", 0)
        stations.sort(key=lambda s: s.get("name", ""))
        body = {"stations": stations, "comparison": comparison, "hour": hour}
        return {"statusCode": 200, "headers": CORS, "body": json.dumps(body)}
    except Exception as e:
        return {"statusCode": 500, "headers": CORS, "body": json.dumps({"error": repr(e)})}
