"""
REFLUX decision engine.

This is the "AI brain" of the platform. For each station it:
  1. Forecasts hourly charging demand (daily seasonality + peaks).
  2. Predicts hourly grid availability (outage windows).
  3. Estimates hourly solar generation.
  4. Runs a least-cost energy-source optimizer that PROACTIVELY pre-charges a
     battery buffer ahead of a predicted outage and discharges it instead of
     running a diesel generator.

It also computes a naive REACTIVE baseline (grid -> generator, no smart buffer,
downtime at the moment an outage hits) so we can quantify the value REFLUX adds.

Pure, deterministic Python. No AWS needed to run/test this file.
"""

# ---- Cost model (Naira per kWh) -------------------------------------------
SOLAR = 0        # already paid for, marginal cost ~0
GRID = 50        # cheap when available
BATTERY = 30     # energy previously stored cheaply
GENERATOR = 250  # diesel — expensive

# ---- Battery model --------------------------------------------------------
CAPACITY = 200.0       # kWh
START_SOC = 90.0       # kWh
CHARGE_MAX = 60.0      # kWh per hour
DISCHARGE_MAX = 100.0  # kWh per hour
RESERVE = 10.0         # keep a floor

# ---- Stations -------------------------------------------------------------
# grid_outage: list of hours the grid is DOWN at this station
STATIONS = [
    {
        "id": "ikeja",
        "name": "Ikeja Hub",
        "lat": 6.6018, "lng": 3.3515,
        "scale": 1.2,
        "grid_outage": [],            # healthy — grid up all day
    },
    {
        "id": "surulere",
        "name": "Surulere Station",
        "lat": 6.5005, "lng": 3.3580,
        "scale": 1.0,
        "grid_outage": [18, 19, 20],  # the headline blackout — evening peak, no sun
    },
    {
        "id": "lekki",
        "name": "Lekki Point",
        "lat": 6.4318, "lng": 3.4515,
        "scale": 0.9,
        "grid_outage": [9, 10, 20, 21],  # intermittent — shows buffer in action
    },
]


def demand_kw(hour, scale):
    """Forecasted charging demand (kWh for the hour)."""
    base = 18
    morning = 42 if 7 <= hour <= 9 else 0
    midday = 20 if 11 <= hour <= 14 else 0
    evening = 50 if 18 <= hour <= 21 else 0
    night = -8 if (hour <= 5 or hour >= 23) else 0
    return round(max(8, (base + morning + midday + evening + night)) * scale, 1)


def solar_kw(hour, scale):
    """Estimated solar generation (kWh for the hour) — daytime bell curve."""
    if hour < 6 or hour > 18:
        return 0.0
    # peak at 12
    peak = 65
    val = peak * (1 - ((hour - 12) / 6.0) ** 2)
    return round(max(0.0, val) * scale, 1)


def grid_up(hour, outage):
    return hour not in outage


def outage_soon(outage, hour, lookahead=3):
    return any((hour < o <= hour + lookahead) for o in outage)


def optimize_station(cfg):
    """Run the REFLUX proactive optimizer + the naive baseline for one station."""
    outage = cfg["grid_outage"]
    scale = cfg["scale"]
    battery = START_SOC
    plan = []
    reflux_cost = 0.0
    reflux_met = 0
    baseline_cost = 0.0
    baseline_met = 0

    for h in range(24):
        need = demand_kw(h, scale)
        solar = solar_kw(h, scale)
        up = grid_up(h, outage)

        # ---------------- REFLUX (proactive) ----------------
        remaining = need
        used_solar = min(remaining, solar)
        remaining -= used_solar
        solar_left = solar - used_solar
        charging = False
        source = "solar"
        reason = ""

        if up:
            # serve remainder from grid
            if remaining > 0:
                reflux_cost += remaining * GRID
                source = "grid" if remaining >= used_solar else "solar"
                remaining = 0
            else:
                source = "solar"
            # charge buffer from surplus solar
            charge = min(solar_left, CAPACITY - battery, CHARGE_MAX)
            battery += charge
            if charge > 0:
                charging = True
            # proactive top-up from grid ONLY if a coming outage won't be solar-covered
            upcoming = next((o for o in sorted(outage) if h < o <= h + 3), None)
            if upcoming is not None and (demand_kw(upcoming, scale) - solar_kw(upcoming, scale)) > 0:
                topup = min(CAPACITY - battery, CHARGE_MAX - charge)
                if topup > 0:
                    battery += topup
                    reflux_cost += topup * GRID
                    charging = True
            reason = "Grid up — serving load" + (", pre-charging buffer" if charging else "")
        else:
            # OUTAGE: lean on battery buffer, generator only as last resort
            from_batt = min(remaining, max(0, battery - RESERVE), DISCHARGE_MAX)
            battery -= from_batt
            remaining -= from_batt
            reflux_cost += from_batt * BATTERY
            if remaining > 0.01:
                reflux_cost += remaining * GENERATOR
                remaining = 0
                source = "generator"
                reason = "Outage — buffer low, generator covering the gap"
            else:
                source = "battery"
                reason = "Outage — riding through on battery buffer (generator avoided)"
        reflux_met += 1  # REFLUX always meets demand (proactive)

        # ---------------- BASELINE (reactive, no smart buffer) ----------------
        b_remaining = need - min(need, solar)
        if up:
            baseline_cost += b_remaining * GRID
            baseline_met += 1
        else:
            # reactive: the first hour of an outage is downtime before diesel spins up
            if h == min([o for o in outage if o >= h], default=h) and h in outage and (h - 1) not in outage:
                # outage onset -> downtime this hour
                pass  # no cost, but demand unmet
            else:
                baseline_cost += b_remaining * GENERATOR
                baseline_met += 1

        plan.append({
            "hour": h,
            "demand_kw": round(need, 1),
            "grid_status": "up" if up else "down",
            "solar_kw": round(solar, 1),
            "battery_soc": round(100 * battery / CAPACITY, 1),
            "source": source,
            "reason": reason,
            "est_cost": round(reflux_cost, 0),
        })

    return {
        "id": cfg["id"],
        "name": cfg["name"],
        "lat": cfg["lat"],
        "lng": cfg["lng"],
        "plan": plan,
        "reflux_cost": round(reflux_cost, 0),
        "baseline_cost": round(baseline_cost, 0),
        "reflux_met": reflux_met,
        "baseline_met": baseline_met,
    }


def build_network():
    """Compute all stations + the network comparison summary."""
    stations = [optimize_station(c) for c in STATIONS]
    total_hours = 24 * len(stations)
    reflux_cost = sum(s["reflux_cost"] for s in stations)
    baseline_cost = sum(s["baseline_cost"] for s in stations)
    reflux_up = sum(s["reflux_met"] for s in stations)
    baseline_up = sum(s["baseline_met"] for s in stations)
    comparison = {
        "reflux_cost": reflux_cost,
        "baseline_cost": baseline_cost,
        "cost_saved": baseline_cost - reflux_cost,
        "savings_pct": round(100 * (baseline_cost - reflux_cost) / baseline_cost, 1) if baseline_cost else 0,
        "reflux_uptime": round(100 * reflux_up / total_hours, 1),
        "baseline_uptime": round(100 * baseline_up / total_hours, 1),
    }
    return stations, comparison


if __name__ == "__main__":
    import json
    stations, comparison = build_network()
    for s in stations:
        print(f"\n=== {s['name']} ===  reflux ₦{s['reflux_cost']:.0f}  baseline ₦{s['baseline_cost']:.0f}")
        for p in s["plan"]:
            if p["grid_status"] == "down" or p["hour"] in (8, 12, 19):
                print(f"  h{p['hour']:>2} {p['grid_status']:<4} demand {p['demand_kw']:>5} "
                      f"solar {p['solar_kw']:>5} batt {p['battery_soc']:>5}% -> {p['source']:<9} {p['reason']}")
    print("\n=== NETWORK COMPARISON ===")
    print(json.dumps(comparison, indent=2))
