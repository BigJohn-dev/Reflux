# REFLUX — Full Execution Guide
### Solo · event day · everything you need from zero to submitted

You already de-risked the plumbing (SAM, Lambda, API Gateway, DynamoDB, Bedrock all confirmed working in `us-east-1`, model `us.anthropic.claude-haiku-4-5-20251001-v1:0`). This guide takes the code you now have and gets it deployed, demoed, and submitted.

Run commands from the `reflux/` folder. Windows: use PowerShell or Command Prompt; `copy` is shown for cmd (`cp` works in PowerShell).

---

## STEP 1 — Deploy the backend (~15 min)

```powershell
cd backend
sam build
sam deploy --guided
```

Guided answers: stack name `reflux`, region `us-east-1`, confirm changeset `Y`, allow IAM role creation `Y`, disable rollback `N`, **both** functions "no auth, OK?" `Y`, save config `Y`, then **press Enter** for the config-file and environment prompts.

When it finishes, copy the **`ApiBase`** value from the Outputs (e.g. `https://abc123.execute-api.us-east-1.amazonaws.com`). You'll need it twice below.

> This creates the `reflux-data` table, both Lambdas, and the HTTP API with CORS already enabled.

---

## STEP 2 — Seed the data (~3 min)

```powershell
cd ../engine
pip install -r requirements.txt
python seed.py --region us-east-1
```

You should see `Seeded 3 stations + comparison + clock` and the savings figure. Confirm the API works:

```powershell
curl https://<your-ApiBase>/state
```

You should get JSON with three stations and a comparison block.

Test the advisor (Bedrock):

```powershell
curl -X POST https://<your-ApiBase>/advisor -H "Content-Type: application/json" -d "{\"question\":\"What should I focus on right now?\"}"
```

A plain-English answer means the whole stack is live.

---

## STEP 3 — Run the dashboard (~5 min)

```powershell
cd ../frontend
copy .env.example .env
```

Open `.env` and paste your API base:

```
VITE_API_BASE=https://<your-ApiBase>
```

Then:

```powershell
npm install
npm run dev
```

Open the local URL it prints. You should see the live network band, three station cards, and the advisor. This local view is perfectly fine for recording the demo video.

---

## STEP 4 — Animate the day (for the demo) (~1 min)

In a **second terminal**, leave this running while you record:

```powershell
cd engine
python simulator.py --interval 3
```

It steps through 24 hours (3 seconds each). Watch Surulere flip to **battery buffer** at 18:00 when its grid drops, ride the evening blackout, and the network savings climb — the generator never starts. That's your hero moment.

Tip: `python simulator.py --start 16 --interval 4` to linger near the blackout while filming.

---

## STEP 5 — Put the dashboard on a public URL (~15 min)

Vite bakes `VITE_API_BASE` in at build time, so set `.env` first, then build:

```powershell
cd frontend
npm run build
```

Create a public S3 website and upload `dist/`:

```powershell
aws s3 mb s3://reflux-dash-CHANGEME --region us-east-1
aws s3 website s3://reflux-dash-CHANGEME --index-document index.html
aws s3api put-public-access-block --bucket reflux-dash-CHANGEME --public-access-block-configuration "BlockPublicAcls=false,IgnorePublicAcls=false,BlockPublicPolicy=false,RestrictPublicBuckets=false"
```

Create `policy.json`:

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": "*",
    "Action": "s3:GetObject",
    "Resource": "arn:aws:s3:::reflux-dash-CHANGEME/*"
  }]
}
```

```powershell
aws s3api put-bucket-policy --bucket reflux-dash-CHANGEME --policy file://policy.json
aws s3 sync dist/ s3://reflux-dash-CHANGEME
```

Your live URL: `http://reflux-dash-CHANGEME.s3-website-us-east-1.amazonaws.com`

(Use a globally-unique bucket name — replace `CHANGEME`.)

---

## STEP 6 — Smoke test twice

Before recording, run the full flow end to end two times: simulator running → dashboard updating → advisor answering. If anything is flaky, fix it now, not on camera.

---

## DEMO RUN-OF-SHOW (for the YouTube video, 60–90s)

1. **Hook:** "In Nigeria the grid fails without warning — for EV charging operators that's lost riders or wasted diesel."
2. **Show the dashboard** calm in the morning, all stations on grid/solar.
3. **The moment:** let the clock hit 18:00 — Surulere's grid drops, it flips to **battery buffer**, generator stays off. Point to the rising "saved today" figure.
4. **The proof:** read the headline — ~30% lower cost, 100% vs 95.8% uptime.
5. **The AI:** click a question; let the Bedrock advisor explain the call in plain English.
6. **Close:** "REFLUX — know when the power drops, before it does. Built solo in 12 hours on AWS." Tag Arthurite.

Record the simulator moment first while it's fresh; narration can be redone, a broken take can't.

---

## SUBMISSION CHECKLIST

- [ ] Public GitHub repo (push this whole folder; the README is ready)
- [ ] Live demo URL (Step 5)
- [ ] AWS architecture diagram (ask me — I'll generate it)
- [ ] YouTube demo video (Demo run-of-show)
- [ ] Statement of Work (already drafted — fill your name, export to PDF)
- [ ] Compiled social-media post links (≥4, tag Arthurite)

---

## CATCH-UP TIMELINE (you're behind — compress to this)

| Block | Task | Cap |
|------|------|-----|
| Now → +20m | Push repo, post "building" on socials | 20m |
| +20m → +45m | Deploy backend (Step 1) | 25m |
| +45m → +55m | Seed + verify API & advisor (Step 2) | 10m |
| +55m → +1h20 | Frontend running locally (Step 3) | 25m |
| +1h20 → +1h40 | Simulator + smoke test (Step 4, 6) | 20m |
| +1h40 → +2h10 | Host on S3 (Step 5) + post screenshot | 30m |
| +2h10 → +3h00 | Record + edit + upload video | 50m |
| +3h00 → +3h45 | SOW + architecture diagram + README polish | 45m |
| +3h45 → +4h15 | Compile links, submit, final post | 30m |

That's ~4 hours of focused work. Everything past the live demo is documentation — if you're tight, the order to protect is: working demo → video → submission form. Cut polish, never those.

---

## CLAUDE CODE BACKUP PROMPTS

If you need to fix or extend something fast, paste these into Claude Code from the relevant folder:

- **CORS / API error:** "My React app at [url] gets a CORS or network error calling GET /state and POST /advisor on my API Gateway HTTP API defined in backend/template.yaml. Diagnose and fix, keeping AllowOrigins '*'."
- **Bedrock fails:** "My advisor Lambda (backend/src/advisor.py) calls Bedrock converse with model us.anthropic.claude-haiku-4-5-20251001-v1:0 and returns an error: [paste]. Fix it — check IAM bedrock:InvokeModel and the inference-profile id."
- **Tune the story:** "In engine/reflux_engine.py, change Surulere's outage to [hours] and rebalance the battery so the generator is fully avoided; re-run and show me the new network numbers."
- **Add a station:** "Add a 4th station to engine/reflux_engine.py and make sure seed.py, the Lambdas, and the dashboard all handle it without code changes."
- **Polish the UI:** "Improve the visual polish of frontend/src/App.jsx and styles.css — stronger load animation and a clearer 'on battery' alert state — without changing the data flow."
- **Deploy help:** "Walk me through hosting frontend/dist on S3 as a public static website in us-east-1, with the exact commands and bucket policy."

---

## TROUBLESHOOTING

- **API 500 / empty:** did you run `seed.py`? Check the region matches (`us-east-1`).
- **Advisor 500:** Bedrock model access — confirm the inference-profile id is enabled in your account (you tested this already).
- **Dashboard blank / "Cannot reach the API":** `VITE_API_BASE` not set, or set *after* build. Rebuild after editing `.env`.
- **`sam deploy` asks about an unsupported config file:** you typed a value at the `[samconfig.toml]` prompt — just press Enter there.
