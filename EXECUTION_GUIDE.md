# REFLUX — Execution Guide (deploy → demo → submit)

Everything you need to take this from files to a submitted project. Work top to bottom.

**What you have**
```
reflux/
├── backend/
│   ├── template.yaml          # SAM: DynamoDB + 3 Lambdas + HTTP API + Bedrock perms
│   └── src/
│       ├── common.py          # simulation + optimizer (the "brain" logic)
│       ├── api.py             # GET /stations /comparison /stations/{id}/plan
│       ├── advisor.py         # POST /advisor  -> Bedrock (Claude Haiku 4.5)
│       └── brain.py           # computes 24h plans + comparison, writes to DynamoDB
├── frontend/
│   └── index.html             # self-contained dashboard (works offline, goes live with API URL)
└── architecture_diagram.svg   # submission deliverable
```

---

## PART A — Deploy the backend (~15 min)

You already proved this exact toolchain works last night, so this is familiar ground.

```cmd
cd reflux\backend
sam build
sam deploy --guided
```

Guided prompts: stack name `reflux`, region `us-east-1`, confirm changeset `Y`, allow IAM role creation `Y`, disable rollback `N`, **each "Function has no authentication, Is this okay?" → `Y`**, save config `Y`, then **press Enter** for the config file name and environment.

When it finishes, copy the **`ApiBaseUrl`** from the Outputs (looks like `https://xxxx.execute-api.us-east-1.amazonaws.com`).

**Seed the data** (run the brain once to fill DynamoDB):

```cmd
aws lambda invoke --function-name reflux-brain out.json
type out.json
```

You should see `{"seeded": 5}`. Test the API:

```cmd
curl https://YOUR-API/comparison
curl https://YOUR-API/stations
```

You want JSON back with the cost/uptime numbers and three stations.

> If `/advisor` errors on Bedrock access, confirm the inference profile `us.anthropic.claude-haiku-4-5-20251001-v1:0` is the one you tested and that model access is granted in the Bedrock console. The model ID lives in `template.yaml` under `AdvisorFunction` if you need to swap it.

---

## PART B — Connect & host the dashboard (~10 min)

1. Open `frontend/index.html` in a text editor.
2. Find this line near the bottom and paste your API base URL:
   ```js
   window.REFLUX_API = "https://YOUR-API.execute-api.us-east-1.amazonaws.com";
   ```
3. Open the file in your browser. The status pill should flip to **LIVE · AWS** and the advisor now calls Bedrock for real. (Leave `REFLUX_API` empty and it still runs fully in DEMO MODE — useful as a backup.)

**Host it for the live-demo link** (S3 static site):

```cmd
aws s3 mb s3://reflux-demo-YOURNAME
aws s3 website s3://reflux-demo-YOURNAME --index-document index.html
aws s3 cp frontend\index.html s3://reflux-demo-YOURNAME/ --acl public-read
```

Your URL: `http://reflux-demo-YOURNAME.s3-website-us-east-1.amazonaws.com`
(If public-read is blocked by account settings, AWS Amplify Hosting drag-and-drop is the fastest alternative — or just demo from the local file for the video.)

---

## PART C — The dashboard demo (what to show)

1. Land on the page — three big numbers up top: **₦ saved, % cheaper, uptime**.
2. Hit **▶ Play** — the timeline animates through 24 hours. Watch the source bars change colour.
3. Stop around **hour 19–20**: Ikeja GRA goes **GRID DOWN**, solar is zero, and it flips to **Battery Buffer** — the pin pulses red, the generator never starts.
4. Point at the headline: **42% cheaper, 100% uptime vs 95%.**
5. Ask the **Advisor**: tap "Why is a station on battery?" — Bedrock answers in plain English, grounded in the live data.

That sequence *is* your video.

---

## PART D — Finish the deliverables (order, since you're tight)

| # | Deliverable | How | Time |
|---|-------------|-----|------|
| 1 | **GitHub repo** | `git init` in `reflux/`, push public. Add the README below. | 10 min |
| 2 | **Architecture diagram** | `architecture_diagram.svg` — done. Open in browser, screenshot for slides. | ✓ |
| 3 | **Live demo link** | Part B S3 URL (or local for video). | done in B |
| 4 | **Demo video** | Screen-record the Part C sequence. Lead with the blackout + battery moment, end on the advisor. 60–90s. Upload to YouTube. | 45 min |
| 5 | **Statement of Work** | Use the SOW from the Build Package; fill your name. Export to PDF. | 15 min |
| 6 | **Social posts** | Post the dashboard + the 42% number, tag Arthurite Integrated. | 10 min |
| 7 | **Submit** | All links into the submission form. | 10 min |

**README starter** (drop in `reflux/README.md`):
> **REFLUX** — AI energy intelligence for EV charging & swap operators in Nigeria. Forecasts demand, predicts grid outages, and dispatches solar + battery buffer to ride through blackouts — 42% cheaper than grid-then-diesel, at 100% uptime. Built on AWS (Lambda, DynamoDB, API Gateway, EventBridge, Bedrock). Problem #9, One With AI × AWS. [demo link] · [video].

---

## PART E — Claude Code prompts (if you need to extend or fix)

Use these inside Claude Code against this repo:

- **Fix a deploy error:** *"My `sam deploy` failed with this error: [paste]. The template is `backend/template.yaml`. Diagnose and fix it without changing the architecture."*
- **Add a station:** *"In `backend/src/common.py`, add a fourth Lagos station with a morning outage window, keeping the optimizer logic intact. Re-run to confirm the comparison numbers still favour REFLUX."*
- **Polish the UI:** *"In `frontend/index.html`, add a subtle count-up animation to the three headline stat numbers on load. Keep the control-room aesthetic and don't break the timeline."*
- **Harden the advisor:** *"In `backend/src/advisor.py`, add a 2-second timeout fallback that returns a sensible canned answer if Bedrock is slow, so the live demo never hangs."*

---

## Troubleshooting fast-reference
- **CORS error in browser console** → confirm the API base URL has no trailing slash and the stack deployed the `RefluxApi` CORS config.
- **Dashboard shows DEMO MODE despite API set** → the fetch failed silently; open the API `/comparison` URL directly in a browser to see the error.
- **Advisor returns an error** → almost always Bedrock model access or the inference-profile ID. Re-confirm with last night's `bedrock_test.py`.
- **`sam build` fails on Python version** → set `Runtime` in `template.yaml` to match your local Python, or `sam build --use-container` (needs Docker).
