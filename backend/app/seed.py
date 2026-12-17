"""Deterministic demo seeding for TransitHub.

Seed timestamps are relative to "now": trips start mid-journey so live positions
match docs/API.md section 7, and today's analytics are always non-zero.

Helpers:
- ``_stop_fracs`` projects each stop (a path vertex) onto the route path so the
  simulator can derive stop fractions from real path distance.
- ``seed_database`` writes all seed data in one SQLite transaction.
"""
from __future__ import annotations

import json
import random
from datetime import datetime, time as dtime, timedelta

from .core import SAST, iso, round_half_up, safe_today_ts, sast_hour, utcnow
from .db import write_tx
from .seed_data import (
    FICTIONAL_NOTE,
    JOZI_HOURLY_TARGET,
    LONG_DISTANCE_BOOKING_NOTE,
    OPERATORS,
    ROUTES,
    SEED_ALERTS,
    SEED_PASSES,
    SEED_TOPUPS,
    STOPS,
    TRIPS,
    TRIP_WALKUPS,
    WALKUP_SCHEDULE,
)
from .sim import path_metrics


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #
def _stop_coords() -> dict[str, tuple[float, float]]:
    return {s[0]: (float(s[3]), float(s[4])) for s in STOPS}


def _route_path(route: dict, coords: dict[str, tuple[float, float]]) -> list[list[float]]:
    path: list[list[float]] = []
    for item in route["path"]:
        if isinstance(item, str):
            lat, lng = coords[item]
            path.append([lat, lng])
        else:
            path.append([float(item[0]), float(item[1])])
    return path


def _stop_fracs(
    path: list[list[float]], stop_ids: list[str], coords: dict[str, tuple[float, float]]
) -> list[float]:
    vertex_index: dict[tuple[float, float], int] = {}
    for i, point in enumerate(path):
        vertex_index.setdefault((round(point[0], 6), round(point[1], 6)), i)
    cum, total = path_metrics(path)
    fracs: list[float] = []
    for stop_id in stop_ids:
        lat, lng = coords[stop_id]
        idx = vertex_index.get((round(lat, 6), round(lng, 6)))
        if idx is None:
            raise ValueError(f"Stop {stop_id} is not a vertex of the route path")
        fracs.append(cum[idx] / total if total > 0 else 0.0)
    return fracs


def _timestamp_today_at(now: datetime, hour: int, minute: int, second: int = 0) -> str:
    """ISO timestamp for a SAST wall-clock time on today's SAST date."""
    local_date = now.astimezone(SAST).date()
    local = datetime.combine(local_date, dtime(hour=hour, minute=minute, second=second), tzinfo=SAST)
    return iso(local)


def seed_database(conn) -> None:
    now = utcnow()
    now_iso = iso(now)
    rng = random.Random(20260717)
    coords = _stop_coords()

    with write_tx(conn):
        # ---- meta ---------------------------------------------------------
        conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('seeded_at', ?)", (now_iso,))
        conn.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('seed_note', ?)", (FICTIONAL_NOTE,))

        # ---- operators ----------------------------------------------------
        for op in OPERATORS:
            conn.execute(
                "INSERT INTO operators(id, name, short_name, tagline, color, kind, description, operating_area, on_time_percent) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (op["id"], op["name"], op["short_name"], op["tagline"], op["color"], op["kind"],
                 op["description"], op["operating_area"], op["on_time_percent"]),
            )

        # ---- stops --------------------------------------------------------
        for stop_id, name, area, lat, lng in STOPS:
            conn.execute(
                "INSERT INTO stops(id, name, area, lat, lng) VALUES (?, ?, ?, ?, ?)",
                (stop_id, name, area, float(lat), float(lng)),
            )
        stop_names = {s[0]: s[1] for s in STOPS}

        # ---- routes + route_stops ----------------------------------------
        route_lookup: dict[str, dict] = {}
        for route in ROUTES:
            stop_ids = [item for item in route["path"] if isinstance(item, str)]
            path = _route_path(route, coords)
            fracs = _stop_fracs(path, stop_ids, coords)
            duration = route["duration_minutes"]
            minutes: list[int] = []
            for i, frac in enumerate(fracs):
                if i == 0:
                    m = 0
                elif i == len(fracs) - 1:
                    m = duration
                else:
                    m = round_half_up(frac * duration)
                if minutes:
                    m = max(m, minutes[-1])
                minutes.append(min(m, duration))
            booking_enabled = 1 if route["kind"] == "local" else 0
            booking_note = None if booking_enabled else LONG_DISTANCE_BOOKING_NOTE
            conn.execute(
                """
                INSERT INTO routes(id, code, name, kind, operator_id, fare_credits, color,
                    frequency_minutes, headway_text, operates, days, first_bus, last_bus,
                    duration_minutes, sim_duration_seconds, description, booking_enabled,
                    booking_note, on_time_percent, path_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    route["id"], route["code"], route["name"], route["kind"], route["operator_id"],
                    route["fare_credits"], route["color"], route["frequency_minutes"],
                    route["headway_text"], route["operates"], route["days"], route["first_bus"],
                    route["last_bus"], route["duration_minutes"], route["sim_duration_seconds"],
                    route["description"], booking_enabled, booking_note, route["on_time_percent"],
                    json.dumps(path),  # compact JSON
                ),
            )
            for order, (stop_id, frac, mins) in enumerate(zip(stop_ids, fracs, minutes)):
                conn.execute(
                    "INSERT INTO route_stops(route_id, stop_id, ord, minutes_from_origin, frac) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (route["id"], stop_id, order, int(mins), round(float(frac), 8)),
                )
            route_lookup[route["id"]] = {
                **route,
                "stops": stop_ids,
                "stop_names": [stop_names[s] for s in stop_ids],
                "stop_fracs": dict(zip(stop_ids, fracs)),
            }

        # ---- trips + walkups ---------------------------------------------
        trip_lookup: dict[str, dict] = {}
        for (trip_id, route_id, bus_id, bus_label, registration, driver, capacity,
             initial_progress, crowding) in TRIPS:
            route = route_lookup[route_id]
            started_at = now - timedelta(seconds=initial_progress * route["sim_duration_seconds"])
            conn.execute(
                """
                INSERT INTO trips(trip_id, route_id, bus_id, bus_label, registration, driver_name,
                    capacity, status, started_at, frozen_progress, crowding, run_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'running', ?, ?, ?, 1, ?)
                """,
                (trip_id, route_id, bus_id, bus_label, registration, driver, capacity,
                 iso(started_at), initial_progress, crowding, now_iso),
            )
            boardings, alightings = TRIP_WALKUPS[trip_id]
            conn.execute(
                "INSERT INTO walkups(trip_id, boardings, alightings) VALUES (?, ?, ?)",
                (trip_id, boardings, alightings),
            )
            trip_lookup[trip_id] = {"route_id": route_id, "capacity": capacity}

        # ---- seed wallets, topups, passes ---------------------------------
        # Wallet created "earlier today" (before passes and top-ups).
        wallet_ids: dict[int, str] = {}
        wallet_credits: dict[int, int] = {}
        txn_seq = 0

        def add_txn(wallet_id: str, txn_type: str, amount: int, description: str,
                    reference: str | None, operator_id: str | None, created_at: str) -> None:
            nonlocal txn_seq
            txn_seq += 1
            conn.execute(
                "INSERT INTO transactions(id, wallet_id, type, amount_credits, description, reference, operator_id, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (f"txn-seed-{txn_seq:04d}", wallet_id, txn_type, amount, description, reference, operator_id, created_at),
            )

        for n in range(1, len(SEED_PASSES) + 1):
            wallet_id = f"seed-wallet-{n:02d}"
            created = safe_today_ts(now, rng.uniform(95, 120))
            wallet_ids[n] = wallet_id
            wallet_credits[n] = 120
            conn.execute(
                "INSERT INTO wallets(id, device_id, display_name, credits, pin_hash, pin_salt, pin_iterations, created_at, updated_at) "
                "VALUES (?, ?, ?, 120, NULL, NULL, NULL, ?, ?)",
                (wallet_id, f"seed-device-{n:02d}", f"Seed rider {n:02d}", iso(created), iso(created)),
            )
            add_txn(wallet_id, "welcome", 120, "Welcome credits (demo)", None, None, iso(created + timedelta(seconds=2)))

        # Top-ups: spread over the last ~90 minutes so recent_activity shows a mix of
        # top-ups, passes and boardings for both operators.
        jozi_topup_offsets = [18, 21, 55, 70, 88]
        jozi_topup_index = 0
        highveld_topup_index = 0
        topup_plan: list[tuple[int, int, str]] = []
        for wallet_no, amounts in SEED_TOPUPS.items():
            for amount in amounts:
                if wallet_no <= 11:
                    offset = jozi_topup_offsets[jozi_topup_index % len(jozi_topup_offsets)]
                    jozi_topup_index += 1
                else:
                    offset = 88 - (highveld_topup_index % 70)
                    highveld_topup_index += 1
                topup_plan.append((wallet_no, amount, iso(safe_today_ts(now, offset))))
        topup_plan.sort(key=lambda item: item[2])
        for wallet_no, amount, ts in topup_plan:
            op = "jozi-metro" if wallet_no <= 11 else "highveld-coaches"
            add_txn(wallet_ids[wallet_no], "topup", amount, "Top-up (demo)", None, op, ts)
            wallet_credits[wallet_no] += amount

        pass_rows: list[dict] = []
        for index, (reference, trip_id, boarding, alighting, passengers, status,
                    age_minutes, board_code, wallet_no) in enumerate(SEED_PASSES, start=1):
            route_id = trip_lookup[trip_id]["route_id"]
            route = route_lookup[route_id]
            fare = route["fare_credits"]
            total = fare * passengers
            created = safe_today_ts(now, age_minutes)
            created_iso = iso(created)
            valid_until = iso(created + timedelta(minutes=60))
            boarded_at = None
            if status == "boarded":
                boarded_dt = created + timedelta(minutes=rng.randint(2, 8))
                if boarded_dt > now:
                    boarded_dt = now
                boarded_at = iso(boarded_dt)
            pass_id = f"pass-seed-{index:02d}"
            conn.execute(
                """
                INSERT INTO passes(id, reference, wallet_id, trip_id, route_id, boarding_stop_id,
                    alighting_stop_id, passengers, unit_fare_credits, total_credits, status,
                    boarding_code, created_at, boarded_at, completed_at, valid_until, run_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, 1)
                """,
                (pass_id, reference, wallet_ids[wallet_no], trip_id, route_id, boarding, alighting,
                 passengers, fare, total, status, board_code, created_iso, boarded_at, valid_until),
            )
            wallet_credits[wallet_no] -= total
            add_txn(
                wallet_ids[wallet_no], "fare", -total,
                f"Pass {reference} · {route['code']} · {passengers} passenger"
                + ("" if passengers == 1 else "s"),
                reference, route["operator_id"], created_iso,
            )
            pass_rows.append({
                "reference": reference, "trip_id": trip_id, "route_id": route_id,
                "passengers": passengers, "status": status, "created_at": created_iso,
                "boarded_at": boarded_at,
            })

        # Persist final seed wallet balances (credits = 120 + topups - fares).
        for wallet_no, wallet_id in wallet_ids.items():
            conn.execute(
                "UPDATE wallets SET credits = ? WHERE id = ?",
                (wallet_credits[wallet_no], wallet_id),
            )

        # ---- boarding_log: walk-ups + boarded pass passengers -------------
        bl_seq = 0

        def add_board_row(operator_id: str, route_id: str, trip_id: str | None,
                          source: str, passengers: int, created_at: str) -> None:
            nonlocal bl_seq
            bl_seq += 1
            conn.execute(
                "INSERT INTO boarding_log(id, operator_id, route_id, trip_id, source, passengers, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (f"bl-seed-{bl_seq:04d}", operator_id, route_id, trip_id, source, passengers, created_at),
            )

        # Walk-up boardings per trip, spread across the day.
        for trip_index, (trip_id, route_id, *_rest) in enumerate(TRIPS):
            operator_id = route_lookup[route_id]["operator_id"]
            for slot_index, (hour, passengers) in enumerate(WALKUP_SCHEDULE[trip_id]):
                minute = 4 + ((slot_index * 11 + trip_index * 5) % 48)
                add_board_row(operator_id, route_id, trip_id, "walkup", passengers,
                              _timestamp_today_at(now, hour, minute, 15))

        # Pass passengers who boarded today.
        for row in pass_rows:
            if row["status"] == "boarded" and row["boarded_at"]:
                operator_id = route_lookup[row["route_id"]]["operator_id"]
                add_board_row(operator_id, row["route_id"], row["trip_id"], "pass",
                              row["passengers"], row["boarded_at"])
            elif row["status"] == "boarded":
                # Defensive: a boarded pass always has boarded_at; fall back to created_at.
                operator_id = route_lookup[row["route_id"]]["operator_id"]
                add_board_row(operator_id, row["route_id"], row["trip_id"], "pass",
                              row["passengers"], row["created_at"])

        # Fill Jozi Metro's hourly commuter curve (filler walk-ups on rotating routes).
        jozi_routes = ["jm1", "jm2", "jm3"]
        existing: dict[int, int] = {}
        for r in conn.execute(
            "SELECT created_at, passengers FROM boarding_log WHERE operator_id = 'jozi-metro'"
        ).fetchall():
            h = sast_hour(r["created_at"])
            existing[h] = existing.get(h, 0) + int(r["passengers"])
        filler_index = 0
        for hour in sorted(JOZI_HOURLY_TARGET):
            remaining = JOZI_HOURLY_TARGET[hour] - existing.get(hour, 0)
            if remaining > 0:
                route_id = jozi_routes[filler_index % len(jozi_routes)]
                filler_index += 1
                add_board_row("jozi-metro", route_id, None, "walkup", remaining,
                              _timestamp_today_at(now, hour, 22 + (hour % 3) * 7, 30))

        # ---- seeded alerts ------------------------------------------------
        for spec in SEED_ALERTS:
            created = now - timedelta(minutes=spec["created_minutes_ago"])
            expires = now + timedelta(minutes=spec["expires_minutes_from_now"])
            conn.execute(
                """
                INSERT INTO alerts(id, operator_id, route_id, trip_id, type, severity, title,
                    message, source, created_at, expires_at, active)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (spec["id"], spec["operator_id"], spec["route_id"], spec["trip_id"],
                 spec["type"], spec["severity"], spec["title"], spec["message"],
                 spec["source"], iso(created), iso(expires)),
            )
