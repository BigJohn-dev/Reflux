# REFLUX — AI Energy Intelligence for EV Operators

**Problem #9 · One With AI × AWS Hackathon**

Nigeria's grid is unreliable, which makes EV charging and battery-swap operations
unpredictable and expensive. REFLUX is a cloud platform that **forecasts charging
demand, predicts grid outages, and dispatches the cheapest available energy source**
— putting solar and a stored **battery buffer** ahead of the diesel generator so
stations ride through blackouts.

**Result:** 42% cheaper than a grid-then-diesel operator, at 100% uptime (vs 95%).

## AI
- Demand forecasting + grid-outage prediction (`backend/src/common.py`)
- Least-cost energy-dispatch optimizer using the battery buffer to dodge the generator
- **Amazon Bedrock (Claude Haiku 4.5)** advisor — plain-English operator guidance

## AWS architecture
React dashboard (S3/CloudFront) → API Gateway (HTTP API) → Lambda (`reflux-api`, `reflux-advisor`)
→ DynamoDB (`reflux-data`); EventBridge schedule → Lambda (`reflux-brain`) → DynamoDB; Advisor → Bedrock.
See `architecture_diagram.svg`.

## Run it
See `EXECUTION_GUIDE.md` — `sam build && sam deploy --guided`, seed with the brain Lambda,
paste the API URL into `frontend/index.html`. The dashboard also runs fully offline on embedded data.

Demo: [link] · Video: [link]
