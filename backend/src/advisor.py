"""REFLUX AI advisor. POST /advisor {question} -> Bedrock Claude, with a data-grounded
fallback so the demo never breaks if Bedrock access is still propagating."""
import os, json, boto3

TABLE = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
BEDROCK = boto3.client("bedrock-runtime", region_name=os.environ.get("AWS_REGION", "us-east-1"))
MODEL_ID = os.environ.get("MODEL_ID", "us.anthropic.claude-haiku-4-5-20251001-v1:0")

CORS = {
    "Access-Control-Allow-Origin": "*",
    "Access-Control-Allow-Headers": "*",
    "Access-Control-Allow-Methods": "*",
    "Content-Type": "application/json",
}

SYSTEM = (
    "You are REFLUX, an AI energy advisor for EV charging and battery-swap operators in Nigeria, "
    "where the grid is unreliable. You see live station data: demand, grid status, solar output, "
    "battery-buffer level, and the recommended energy source. Give short, confident, operator-friendly "
    "answers (2-4 sentences). Favour solar and the battery buffer over the diesel generator. "
    "When the grid is down, reassure that stored buffer energy keeps stations online and the "
    "generator stays off. Quote concrete numbers from the data when useful."
)


def _state():
    def read(sk):
        item = TABLE.get_item(Key={"pk": "DATA", "sk": sk}).get("Item")
        return json.loads(item["payload"]) if item else {}
    return {"stations": read("STATIONS"), "comparison": read("COMPARISON")}


def _fallback(state):
    stations = (state.get("stations") or {}).get("stations", [])
    cmp = state.get("comparison") or {}
    saved = cmp.get("cost_saved", 0); pct = cmp.get("savings_pct", 0); up = cmp.get("reflux_uptime", 0)
    down = next((s for s in stations if s.get("grid_status") == "down"), None)
    if down:
        return (f"{down['name']} is in a grid outage and running on its battery buffer at "
                f"{down['battery_soc']}% \u2014 the diesel generator stays off. Across the network "
                f"REFLUX is saving \u20a6{saved:,} ({pct}%) versus grid-then-diesel, at {up}% uptime. "
                f"Hold the buffer and recharge from solar once the grid returns.")
    return (f"All stations are on grid or solar with buffers topped up. You're tracking {up}% uptime "
            f"and saving \u20a6{saved:,} ({pct}%) versus diesel. Pre-charge the buffers ahead of the "
            f"next forecast outage.")


def _resp(code, body):
    return {"statusCode": code, "headers": CORS, "body": json.dumps(body)}


def handler(event, context):
    if event.get("requestContext", {}).get("http", {}).get("method") == "OPTIONS":
        return _resp(200, {})
    state = {}
    try:
        body = json.loads(event.get("body") or "{}")
        question = body.get("question", "What should I do right now?")
        state = _state()
        resp = BEDROCK.converse(
            modelId=MODEL_ID,
            system=[{"text": SYSTEM}],
            messages=[{"role": "user", "content": [
                {"text": f"Live network state:\n{json.dumps(state)}\n\nOperator question: {question}"}
            ]}],
            inferenceConfig={"maxTokens": 350, "temperature": 0.4},
        )
        text = "".join(b.get("text", "") for b in resp["output"]["message"]["content"]).strip()
        return _resp(200, {"answer": text, "mode": "bedrock"})
    except Exception as e:
        return _resp(200, {"answer": _fallback(state), "mode": "fallback", "note": repr(e)[:160]})