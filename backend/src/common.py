"""
REFLUX core logic: simulate three Lagos EV charging stations over 24 hours,
then compute two operating strategies and compare them.

  - BASELINE: use grid when it's up; when the grid fails, start the diesel
    generator (expensive, and a 1-hour spin-up gap = lost uptime).
  - REFLUX:   forecast the outage, pre-charge the battery buffer from solar +
    cheap grid beforehand, then ride through the blackout on stored energy.
    Generator is the last resort, almost never needed.

This module is imported by the Lambdas and is also runnable directly
(`python common.py`) to print the data snapshot used by the frontend fallback.
"""

import json

# ---- Economics (Naira per kWh) -------------------------------------------
COST = {"solar": 0, "grid": 60, "battery": 12, "generator": 280}

BATTERY_CAPACITY = 300.0   # kWh of buffer per station
BATTERY_START = 80.0       # kWh charged at midnight

# ---- Station definitions --------------------------------------------------
# Each station has a grid-outage window (start_hour, end_hour exclusive).
STATIONS = [
    {
        "id": "lekki",
        "name": "Lekki Phase 1 Hub",
        "lat": 6.4474, "lng": 3.4736,
        "outage": (14, 17),          # afternoon DisCo outage
    },
    {
        "id": "surulere",
        "name": "Surulere Swap Point",
        "lat": 6.5005, "lng": 3.3580,
        "outage": (11, 16),          # long midday outage -- the hero scenario
    },
    {
        "id": "ikeja",
        "name": "Ikeja GRA Station",
        "lat": 6.5810, "lng": 3.3420,
        "outage": (19, 21),          # evening dip
    },
]


def demand_kw(hour):
    """Charging demand curve: morning + evening peaks."""
    base = 30
    morning = 70 * _bell(hour, 8, 2.2)
    evening = 90 * _bell(hour, 19, 2.5)
    midday = 25 * _bell(hour, 13, 3.0)
    return round(base + morning + evening + midday, 1)


def solar_kw(hour):
    """Solar generation: zero at night, bell peaking at midday."""
    if hour < 6 or hour > 18:
        return 0.0
    return round(120 * _bell(hour, 12.5, 2.6), 1)


def _bell(x, center, width):
    return 2.718281828 ** (-((x - center) ** 2) / (2 * width ** 2))


def grid_up(station, hour):
    start, end = station["outage"]
    return not (start <= hour < end)


def _hours_to_next_outage(station, hour):
    start, _ = station["outage"]
    return start - hour if hour < start else 999


# --------------------------------------------------------------------------
def simulate_station(station):
    """Return the 24h plan for both strategies for one station."""
    reflux_hours, base_hours = [], []
    reflux_batt = BATTERY_START
    reflux_cost = base_cost = 0.0
    reflux_unmet = base_unmet = 0.0
    total_demand = 0.0

    for h in range(24):
        d = demand_kw(h)
        s = solar_kw(h)
        up = grid_up(station, h)
        total_demand += d

        # ---------------- REFLUX strategy ----------------
        remaining = d
        source = "grid"
        # 1) free solar first
        used_solar = min(s, remaining)
        remaining -= used_solar
        surplus_solar = s - used_solar
        if used_solar > 0 and remaining <= 0:
            source = "solar"
        # 2) charge the buffer when an outage is near (pre-position)
        near_outage = _hours_to_next_outage(station, h) <= 4
        if up:
            # serve remaining demand from grid
            if remaining > 0:
                reflux_cost += remaining * COST["grid"]
                source = "grid" if used_solar == 0 else "solar+grid"
                remaining = 0
            # charge battery: always top up gently, aggressively if outage near
            charge_room = BATTERY_CAPACITY - reflux_batt
            charge = min(charge_room, (60 if near_outage else 20))
            # charge from surplus solar (free) then grid (cheap)
            from_solar = min(surplus_solar, charge)
            from_grid = charge - from_solar
            reflux_batt += charge
            reflux_cost += from_solar * COST["solar"] + from_grid * COST["grid"]
        else:
            # grid down: discharge battery buffer, generator only if empty
            if remaining > 0:
                from_batt = min(reflux_batt, remaining)
                reflux_batt -= from_batt
                remaining -= from_batt
                reflux_cost += from_batt * COST["battery"]
                source = "battery"
                if remaining > 0:
                    reflux_cost += remaining * COST["generator"]
                    source = "generator"
                    remaining = 0
        reflux_unmet += max(remaining, 0)
        reflux_hours.append({
            "hour": h, "demand_kw": d, "solar_kw": s, "grid_up": up,
            "source": source, "battery_soc": round(100 * reflux_batt / BATTERY_CAPACITY),
        })

        # ---------------- BASELINE strategy ----------------
        if up:
            base_cost += d * COST["grid"]
        else:
            # generator spin-up: first outage hour is lost (downtime), then diesel
            start, _ = station["outage"]
            if h == start:
                base_unmet += d            # generator not online yet
            else:
                base_cost += d * COST["generator"]

    reflux_uptime = 100 * (1 - reflux_unmet / total_demand)
    base_uptime = 100 * (1 - base_unmet / total_demand)
    return {
        "station": station,
        "reflux_hours": reflux_hours,
        "reflux_cost": reflux_cost,
        "base_cost": base_cost,
        "reflux_uptime": reflux_uptime,
        "base_uptime": base_uptime,
    }


def recommend_now(reflux_hours, hour):
    """Pick the current-hour recommendation + a human reason."""
    row = reflux_hours[hour]
    reasons = {
        "solar": "Demand fully covered by solar — free energy, zero grid draw.",
        "solar+grid": "Solar first, topping up from grid; buffer charging for later.",
        "grid": "Grid is healthy and cheapest right now; pre-charging the buffer.",
        "battery": "Grid is DOWN — riding through on stored buffer. Generator stays off.",
        "generator": "Buffer depleted — generator engaged as last resort.",
    }
    return row["source"], reasons.get(row["source"], "Balancing available sources.")


def build_snapshot(current_hour=20):
    """Full payload: stations (current state), plans (24h), comparison."""
    sims = [simulate_station(s) for s in STATIONS]
    stations, plans = [], []
    r_cost = b_cost = 0.0
    r_up = b_up = 0.0

    for sim in sims:
        st = sim["station"]
        row = sim["reflux_hours"][current_hour]
        source, reason = recommend_now(sim["reflux_hours"], current_hour)
        stations.append({
            "id": st["id"], "name": st["name"], "lat": st["lat"], "lng": st["lng"],
            "demand_kw": row["demand_kw"], "solar_kw": row["solar_kw"],
            "grid_status": "up" if row["grid_up"] else "down",
            "battery_soc": row["battery_soc"],
            "recommended_source": source, "reason": reason,
        })
        plans.append({"station_id": st["id"], "hours": sim["reflux_hours"]})
        r_cost += sim["reflux_cost"]; b_cost += sim["base_cost"]
        r_up += sim["reflux_uptime"]; b_up += sim["base_uptime"]

    n = len(sims)
    comparison = {
        "baseline_cost": round(b_cost),
        "reflux_cost": round(r_cost),
        "cost_saved": round(b_cost - r_cost),
        "savings_pct": round(100 * (b_cost - r_cost) / b_cost),
        "baseline_uptime": round(b_up / n, 1),
        "reflux_uptime": round(r_up / n, 1),
    }
    return {"current_hour": current_hour, "stations": stations,
            "plans": plans, "comparison": comparison}


if __name__ == "__main__":
    snap = build_snapshot()
    print(json.dumps(snap["comparison"], indent=2))
    print("\nStations now (hour {}):".format(snap["current_hour"]))
    for s in snap["stations"]:
        print(f"  {s['name']:24} grid={s['grid_status']:4} "
              f"src={s['recommended_source']:12} batt={s['battery_soc']}%")
