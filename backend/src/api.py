"""REFLUX read API. One Lambda, three GET routes, reads JSON payloads from DynamoDB."""
import os, json, boto3

TABLE = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
CORS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "*",
    "Access-Control-Allow-Methods": "*",
    "Content-Type": "application/json",
}


def _read(sk):
    item = TABLE.get_item(Key={"pk": "DATA", "sk": sk}).get("Item")
    return json.loads(item["payload"]) if item else None


def _resp(code, body):
    return {"statusCode": code, "headers": CORS, "body": json.dumps(body)}


def handler(event, context):
    path = event.get("rawPath", "")
    try:
        if path.endswith("/plan"):
            station_id = event.get("pathParameters", {}).get("id", "")
            data = _read(f"PLAN#{station_id}")
            return _resp(200, data) if data else _resp(404, {"error": "no plan"})
        if path.endswith("/comparison"):
            return _resp(200, _read("COMPARISON") or {})
        if path.endswith("/stations"):
            return _resp(200, _read("STATIONS") or {"stations": []})
        return _resp(404, {"error": "unknown route", "path": path})
    except Exception as e:
        return _resp(500, {"error": repr(e)})
