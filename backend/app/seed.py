"""Deterministic Limpopo demo seeding for TransitHub v0.2.

Seed timestamps are relative to "now": trips start mid-journey so live positions
match docs/API-V0.2.md section 7.6, and today's analytics are always non-zero.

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
    DRIVERS,
    FICTIONAL_NOTE,
    LONG_DISTANCE_BOOKING_NOTE,
    OPERATORS,
    PM_HOURLY_TARGET,
    REGIONS,
    ROUTES,
    SEED_ADS,
    SEED_ALERTS,
    SEED_PASSES,
    SEED_REPORTS,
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


# --------------------------------------------------------------------------- #
# Seeding
# --------------------------------------------------------------------------- #
def seed_database(conn) -> None:
    now = utcnow()
    now_iso = iso(now)
    rng = random.Random(20260717)
    coords = _stop_coords()

    with write_tx(conn):
        # ---- meta ---------------------------------------------------------
        conn.execute(
            "INSERT INTO meta(key, value) VALUES ('seeded_at', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (now_iso,),
        )
        conn.execute(
            "INSERT INTO meta(key, value) VALUES ('seed_note', ?) "
            "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (FICTIONAL_NOTE,),
        )

        # ---- regions ------------------------------------------------------
        for region_id, name, status, sort_order in REGIONS:
            conn.execute(
                "INSERT INTO regions(id, name, status, sort_order) VALUES (?, ?, ?, ?)",
                (region_id, name, status, sort_order),
            )

        # ---- operators ----------------------------------------------------
        for op in OPERATORS:
            conn.execute(
                """
                INSERT INTO operators(id, name, short_name, tagline, color, kind, description,
                    operating_area, province, since, rating, status, access_code,
                    on_time_percent, sort_order)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    op["id"], op["name"], op["short_name"], op["tagline"], op["color"], op["kind"],
                    op["description"], op["operating_area"], op["province"], op["since"],
                    op["rating"], op["status"], op["access_code"], op["on_time_percent"],
                    op["sort_order"],
                ),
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
        for route_index, route in enumerate(ROUTES, start=1):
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
                    booking_note, on_time_percent, path_json, sort_order)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    route["id"], route["code"], route["name"], route["kind"], route["operator_id"],
                    route["fare_credits"], route["color"], route["frequency_minutes"],
                    route["headway_text"], route["operates"], route["days"], route["first_bus"],
                    route["last_bus"], route["duration_minutes"], route["sim_duration_seconds"],
                    route["description"], booking_enabled, booking_note, route["on_time_percent"],
                    json.dumps(path), route_index,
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

        # ---- drivers ------------------------------------------------------
        driver_lookup: dict[str, dict] = {}
        for (driver_id, name, operator_id, experience_years, rating, languages,
             access_code, bio, sort_order) in DRIVERS:
            conn.execute(
                """
                INSERT INTO drivers(id, operator_id, name, experience_years, rating, bio,
                    languages_json, access_code, status, created_at, sort_order)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)
                """,
                (driver_id, operator_id, name, experience_years, rating, bio,
                 json.dumps(languages), access_code, now_iso, sort_order),
            )
            driver_lookup[driver_id] = {"id": driver_id, "name": name, "operator_id": operator_id}

        # ---- trips + walkups ---------------------------------------------
        trip_lookup: dict[str, dict] = {}
        for (trip_id, route_id, bus_id, bus_label, registration, driver_id, capacity,
             initial_progress, crowding, sort_order) in TRIPS:
            route = route_lookup[route_id]
            started_at = now - timedelta(seconds=initial_progress * route["sim_duration_seconds"])
            driver = driver_lookup[driver_id]
            conn.execute(
                """
                INSERT INTO trips(trip_id, route_id, bus_id, bus_label, registration, driver_id,
                    capacity, status, started_at, frozen_progress, crowding, run_id, created_at,
                    sort_order)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'running', ?, ?, ?, 1, ?, ?)
                """,
                (trip_id, route_id, bus_id, bus_label, registration, driver_id, capacity,
                 iso(started_at), initial_progress, crowding, now_iso, sort_order),
            )
            boardings, alightings = TRIP_WALKUPS[trip_id]
            conn.execute(
                "INSERT INTO walkups(trip_id, boardings, alightings) VALUES (?, ?, ?)",
                (trip_id, boardings, alightings),
            )
            trip_lookup[trip_id] = {
                "route_id": route_id,
                "capacity": capacity,
                "driver_id": driver_id,
                "driver_name": driver["name"],
                "bus_label": bus_label,
                "operator_id": route["operator_id"],
            }

        # ---- seed wallets, topups, passes ---------------------------------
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
                (f"txn-seed-{txn_seq:04d}", wallet_id, txn_type, amount, description, reference,
                 operator_id, created_at),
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
            add_txn(wallet_id, "welcome", 120, "Welcome credits (demo)", None, None,
                    iso(created + timedelta(seconds=2)))

        # Top-ups: spread over the last ~90 minutes; PM has 5 top-ups (270 credits),
        # LC has the rest (7890 credits) so recent_activity shows a mix.
        pm_topup_offsets = [18, 21, 55, 70, 88]
        pm_topup_index = 0
        lc_topup_index = 0
        topup_plan: list[tuple[int, int, str]] = []
        for wallet_no, amounts in SEED_TOPUPS.items():
            for amount in amounts:
                if wallet_no <= 12:
                    offset = pm_topup_offsets[pm_topup_index % len(pm_topup_offsets)]
                    pm_topup_index += 1
                else:
                    offset = 88 - (lc_topup_index % 70)
                    lc_topup_index += 1
                topup_plan.append((wallet_no, amount, iso(safe_today_ts(now, offset))))
        topup_plan.sort(key=lambda item: item[2])
        for wallet_no, amount, ts in topup_plan:
            op = "polokwane-metro" if wallet_no <= 12 else "limpopo-coaches"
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

        for trip_index, (trip_id, route_id, *_rest) in enumerate(TRIPS):
            operator_id = route_lookup[route_id]["operator_id"]
            for slot_index, (hour, passengers) in enumerate(WALKUP_SCHEDULE[trip_id]):
                minute = 4 + ((slot_index * 11 + trip_index * 5) % 48)
                add_board_row(operator_id, route_id, trip_id, "walkup", passengers,
                              _timestamp_today_at(now, hour, minute, 15))

        for row in pass_rows:
            if row["status"] == "boarded" and row["boarded_at"]:
                operator_id = route_lookup[row["route_id"]]["operator_id"]
                add_board_row(operator_id, row["route_id"], row["trip_id"], "pass",
                              row["passengers"], row["boarded_at"])

        # Fill Polokwane Metro's hourly commuter curve (filler walk-ups on rotating routes).
        pm_routes = ["lp1", "lp2", "lp3"]
        existing: dict[int, int] = {}
        for r in conn.execute(
            "SELECT created_at, passengers FROM boarding_log WHERE operator_id = 'polokwane-metro'"
        ).fetchall():
            hour = sast_hour(r["created_at"])
            existing[hour] = existing.get(hour, 0) + int(r["passengers"])
        filler_index = 0
        for hour in sorted(PM_HOURLY_TARGET):
            remaining = PM_HOURLY_TARGET[hour] - existing.get(hour, 0)
            if remaining > 0:
                route_id = pm_routes[filler_index % len(pm_routes)]
                filler_index += 1
                add_board_row("polokwane-metro", route_id, None, "walkup", remaining,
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

        # ---- seeded ads ---------------------------------------------------
        for spec in SEED_ADS:
            created_at = iso(now - timedelta(minutes=spec["created_minutes_ago"]))
            starts_at = iso(now - timedelta(minutes=spec["starts_minutes_ago"]))
            ends_at = iso(now + timedelta(minutes=spec["ends_minutes_from_now"]))
            conn.execute(
                """
                INSERT INTO ads(id, advertiser, title, body, cta_label, cta_url, placement,
                    status, starts_at, ends_at, click_count, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (spec["id"], spec["advertiser"], spec["title"], spec["body"], spec["cta_label"],
                 spec["cta_url"], spec["placement"], spec["status"], starts_at, ends_at,
                 spec["click_count"], created_at, created_at),
            )

        # ---- seeded rider reports -----------------------------------------
        for spec in SEED_REPORTS:
            trip = trip_lookup[spec["trip_id"]]
            route = route_lookup[trip["route_id"]]
            operator_name = next(o["name"] for o in OPERATORS if o["id"] == trip["operator_id"])
            assert trip["operator_id"] == spec["operator_id"], spec
            created_at = iso(now - timedelta(minutes=spec["created_minutes_ago"]))
            resolved_at = (
                iso(now - timedelta(minutes=spec["resolved_minutes_ago"]))
                if spec["resolved_minutes_ago"] is not None
                else None
            )
            conn.execute(
                """
                INSERT INTO reports(id, reference, category, message, status, created_at,
                    resolved_at, resolution_note, operator_id, operator_name, driver_id,
                    driver_name, trip_id, bus_label, route_id, route_code, route_name,
                    reporter_device_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
                """,
                (spec["id"], spec["reference"], spec["category"], spec["message"], spec["status"],
                 created_at, resolved_at, spec["resolution_note"], trip["operator_id"],
                 operator_name, trip["driver_id"], trip["driver_name"], spec["trip_id"],
                 trip["bus_label"], trip["route_id"], route["code"], route["name"]),
            )
