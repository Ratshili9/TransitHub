"""Static demo data for TransitHub: fictional operators, stops, routes, buses, passes and alerts.

Everything here is demo data: operators, schedules, buses and passengers are
fictional; coordinates are real-ish South African locations. Seed timestamps are
derived in ``seed.py`` relative to "now" so the demo always looks live.
"""
from __future__ import annotations

FICTIONAL_NOTE = "Demo data: fictional operators, routes and schedules."

# --------------------------------------------------------------------------- #
# Operators
# --------------------------------------------------------------------------- #
OPERATORS = [
    {
        "id": "jozi-metro",
        "name": "Jozi Metro",
        "short_name": "Jozi Metro",
        "tagline": "Your everyday city bus",
        "color": "#0E6B4F",
        "kind": "local",
        "description": (
            "A fictional Johannesburg city-bus network linking Soweto, Sandton, "
            "Roodepoort and the CBD. Frequent buses, simple fares, no fuss."
        ),
        "operating_area": "Johannesburg",
        "on_time_percent": 92,
    },
    {
        "id": "highveld-coaches",
        "name": "Highveld Coaches",
        "short_name": "Highveld Coaches",
        "tagline": "Comfortable intercity travel",
        "color": "#4B3FC2",
        "kind": "long_distance",
        "description": (
            "A fictional long-distance coach operator connecting Johannesburg with "
            "Durban and Polokwane. Seat reservations open in Phase 2."
        ),
        "operating_area": "Johannesburg – Durban – Polokwane",
        "on_time_percent": 88,
    },
]

# --------------------------------------------------------------------------- #
# Stops: id, name, area, lat, lng
# --------------------------------------------------------------------------- #
STOPS = [
    ("thokoza-park", "Thokoza Park", "Soweto", -26.2485, 27.8780),
    ("maponya-mall", "Maponya Mall", "Soweto", -26.2435, 27.9070),
    ("orlando-stadium", "Orlando Stadium", "Orlando West", -26.2325, 27.9220),
    ("joburg-theatre", "Joburg Theatre", "Braamfontein", -26.1935, 28.0405),
    ("park-station", "Park Station", "Johannesburg CBD", -26.1970, 28.0415),
    ("ellis-park", "Ellis Park", "New Doornfontein", -26.1975, 28.0605),
    ("pan-africa-mall", "Pan Africa Mall", "Alexandra", -26.1037, 28.0908),
    ("marlboro", "Marlboro Gautrain", "Marlboro", -26.0876, 28.1072),
    ("sandton-city", "Sandton City", "Sandton", -26.1075, 28.0555),
    ("rosebank-mall", "Rosebank Mall", "Rosebank", -26.1460, 28.0415),
    ("clearwater-mall", "Clearwater Mall", "Roodepoort", -26.1270, 27.8960),
    ("roodepoort-station", "Roodepoort Station", "Roodepoort", -26.1625, 27.8720),
    ("florida-lake", "Florida Lake", "Florida", -26.1720, 27.9080),
    ("crown-mines", "Crown Mines", "Crown", -26.2070, 27.9850),
    ("heidelberg", "Heidelberg", "Gauteng", -26.5040, 28.3560),
    ("harrismith", "Harrismith", "Free State", -28.2720, 29.1300),
    ("pietermaritzburg", "Pietermaritzburg", "KwaZulu-Natal", -29.6010, 30.3790),
    ("durban-beachfront", "Durban Beachfront", "Durban", -29.8580, 31.0290),
    ("pretoria-station", "Pretoria Station", "Pretoria CBD", -25.7480, 28.1880),
    ("mokopane", "Mokopane", "Limpopo", -24.1940, 29.0100),
    ("polokwane", "Polokwane", "Limpopo", -23.9040, 29.4680),
]

LONG_DISTANCE_BOOKING_NOTE = "Seat reservations open in Phase 2 — buy at the counter for now."

# --------------------------------------------------------------------------- #
# Routes: path items are stop ids (strings) or [lat, lng] waypoints (tuples).
# Stops are always vertices of the path, in travel order.
# --------------------------------------------------------------------------- #
ROUTES = [
    {
        "id": "jm1",
        "code": "JM1",
        "name": "Soweto – CBD",
        "kind": "local",
        "operator_id": "jozi-metro",
        "fare_credits": 15,
        "color": "#0E6B4F",
        "frequency_minutes": 12,
        "headway_text": "Every 12 min",
        "operates": "Mon–Sun · 05:15–22:30",
        "days": "Monday – Sunday",
        "first_bus": "05:15",
        "last_bus": "22:30",
        "duration_minutes": 54,
        "sim_duration_seconds": 420,
        "on_time_percent": 89,
        "description": (
            "A busy cross-town link from Soweto to the edge of the CBD, passing Orlando "
            "Stadium and Park Station. Handy for commuters, shoppers and match days alike."
        ),
        "path": [
            "thokoza-park", "maponya-mall", "orlando-stadium",
            (-26.2285, 27.9380), (-26.2290, 27.9600), (-26.2290, 27.9850),
            (-26.2240, 28.0120), (-26.2140, 28.0280), (-26.2050, 28.0380),
            "joburg-theatre", "park-station",
            (-26.1920, 28.0480), (-26.1945, 28.0550), "ellis-park",
        ],
    },
    {
        "id": "jm2",
        "code": "JM2",
        "name": "Alexandra – Sandton – CBD",
        "kind": "local",
        "operator_id": "jozi-metro",
        "fare_credits": 13,
        # Darkened from #D97828 so white route-code badge text passes WCAG AA (4.5:1).
        "color": "#B45309",
        "frequency_minutes": 15,
        "headway_text": "Every 15 min",
        "operates": "Mon–Sat · 05:30–21:30",
        "days": "Monday – Saturday",
        "first_bus": "05:30",
        "last_bus": "21:30",
        "duration_minutes": 48,
        "sim_duration_seconds": 390,
        "on_time_percent": 93,
        "description": (
            "Connects Alexandra and Marlboro with Sandton's business district and the CBD "
            "via Rosebank. A good option for work, study and shopping trips."
        ),
        "path": [
            "pan-africa-mall", (-26.0985, 28.1010), "marlboro",
            (-26.0930, 28.0880), (-26.1000, 28.0700), "sandton-city",
            (-26.1180, 28.0490), "rosebank-mall",
            (-26.1600, 28.0350), (-26.1780, 28.0330), (-26.1890, 28.0370),
            "joburg-theatre", "park-station",
        ],
    },
    {
        "id": "jm3",
        "code": "JM3",
        "name": "Roodepoort – CBD",
        "kind": "local",
        "operator_id": "jozi-metro",
        "fare_credits": 12,
        "color": "#2F6FA8",
        "frequency_minutes": 20,
        "headway_text": "Every 20 min",
        "operates": "Mon–Fri · 05:45–20:00",
        "days": "Monday – Friday",
        "first_bus": "05:45",
        "last_bus": "20:00",
        "duration_minutes": 42,
        "sim_duration_seconds": 360,
        "on_time_percent": 94,
        "description": (
            "Runs from Roodepoort through Florida Lake and Crown Mines into Park Station. "
            "A straightforward ride for west-side commuters."
        ),
        "path": [
            "clearwater-mall", (-26.1450, 27.8860), "roodepoort-station",
            (-26.1700, 27.8880), "florida-lake",
            (-26.1870, 27.9450), (-26.1970, 27.9680), "crown-mines",
            (-26.2020, 28.0100), (-26.1990, 28.0280), "park-station",
        ],
    },
    {
        "id": "hc1",
        "code": "HC1",
        "name": "Johannesburg – Durban",
        "kind": "long_distance",
        "operator_id": "highveld-coaches",
        "fare_credits": 450,
        "color": "#4B3FC2",
        "frequency_minutes": None,
        "headway_text": "3 departures daily",
        "operates": "Daily · 07:00, 09:30, 14:30",
        "days": "Monday – Sunday",
        "first_bus": "07:00",
        "last_bus": "14:30",
        "duration_minutes": 375,
        "sim_duration_seconds": 900,
        "on_time_percent": 90,
        "description": (
            "An intercity coach from Johannesburg to Durban, stopping at Heidelberg, "
            "Harrismith and Pietermaritzburg along the way. Sit back for a long-distance ride."
        ),
        "path": [
            "park-station", (-26.2500, 28.0900), (-26.3500, 28.2000), (-26.4700, 28.3200),
            "heidelberg", (-26.7000, 28.5800), (-27.0000, 28.6500), (-27.4000, 28.8500),
            (-27.9000, 29.0500), "harrismith", (-28.6000, 29.4000), (-29.0000, 29.7500),
            (-29.3500, 30.0500), (-29.5500, 30.3000), "pietermaritzburg",
            (-29.7500, 30.6500), "durban-beachfront",
        ],
    },
    {
        "id": "hc2",
        "code": "HC2",
        "name": "Johannesburg – Polokwane",
        "kind": "long_distance",
        "operator_id": "highveld-coaches",
        "fare_credits": 320,
        "color": "#B0463C",
        "frequency_minutes": None,
        "headway_text": "3 departures daily",
        "operates": "Daily · 06:30, 11:00, 16:00",
        "days": "Monday – Sunday",
        "first_bus": "06:30",
        "last_bus": "16:00",
        "duration_minutes": 300,
        "sim_duration_seconds": 900,
        "on_time_percent": 86,
        "description": (
            "A daily coach service from Johannesburg to Polokwane via Pretoria, Mokopane "
            "and the Limpopo countryside. Long-distance seats are not bookable in the app yet."
        ),
        "path": [
            "park-station", (-26.1000, 28.0700), (-26.0000, 28.1000), (-25.8500, 28.1500),
            "pretoria-station", (-25.5500, 28.2500), (-25.2000, 28.4500), (-24.9000, 28.4500),
            (-24.6000, 28.6500), (-24.3500, 28.9000), "mokopane", (-24.0500, 29.2000),
            "polokwane",
        ],
    },
]

# --------------------------------------------------------------------------- #
# Buses / trips
# --------------------------------------------------------------------------- #
TRIPS = [
    ("t-jm1-01", "jm1", "bus-jm-01", "Bus 412", "GP 12 AB GP", "Sipho Dlamini", 45, 0.05, "standing"),
    ("t-jm1-02", "jm1", "bus-jm-02", "Bus 418", "GP 34 CD GP", "Thandi Mokoena", 45, 0.55, "seats"),
    ("t-jm2-01", "jm2", "bus-jm-03", "Bus 205", "GP 56 EF GP", "Lerato Khumalo", 40, 0.20, "seats"),
    ("t-jm2-02", "jm2", "bus-jm-04", "Bus 219", "GP 78 GH GP", "Jabu Ndlovu", 40, 0.70, "standing"),
    ("t-jm3-01", "jm3", "bus-jm-05", "Bus 301", "GP 90 JK GP", "Karabo Maseko", 45, 0.40, "full"),
    ("t-hc1-01", "hc1", "bus-hc-01", "Coach 501", "GP 21 LM GP", "Pieter van Wyk", 48, 0.30, "seats"),
    ("t-hc2-01", "hc2", "bus-hc-02", "Coach 507", "GP 43 NP GP", "Nomsa Zulu", 48, 0.65, "standing"),
]

# Current-run walk-ups per trip: (boardings, alightings).
# These are tuned so seeded onboard == boarded pass pax + boardings - alightings
# hits the authoritative targets in docs/API.md section 7.
TRIP_WALKUPS = {
    "t-jm1-01": (38, 5),
    "t-jm1-02": (12, 1),
    "t-jm2-01": (9, 2),
    "t-jm2-02": (26, 5),
    "t-jm3-01": (44, 2),
    "t-hc1-01": (20, 0),
    "t-hc2-01": (30, 0),
}

# Walk-up boardings spread over the day: trip -> [(SAST hour, passengers), ...]
WALKUP_SCHEDULE = {
    "t-jm1-01": [(6, 10), (7, 12), (8, 8), (16, 5), (17, 3)],
    "t-jm1-02": [(7, 4), (8, 3), (16, 3), (17, 2)],
    "t-jm2-01": [(6, 3), (7, 3), (16, 2), (17, 1)],
    "t-jm2-02": [(7, 8), (8, 6), (16, 6), (17, 6)],
    "t-jm3-01": [(6, 8), (7, 12), (8, 8), (15, 4), (16, 6), (17, 6)],
    "t-hc1-01": [(6, 8), (7, 5), (9, 3), (14, 4)],
    "t-hc2-01": [(6, 6), (7, 5), (10, 4), (11, 5), (15, 5), (16, 5)],
}

# Target walk-up boardings by SAST hour for Jozi Metro (plausible commuter curve:
# morning peak 06-08, quieter midday, rising 16-18). Filler rows top up each hour
# so hourly_boardings follows this curve; pass boardings count towards it too.
JOZI_HOURLY_TARGET = {
    5: 6, 6: 30, 7: 48, 8: 32, 9: 12, 10: 10, 11: 8, 12: 10, 13: 8, 14: 10,
    15: 18, 16: 30, 17: 34, 18: 18, 19: 8, 20: 5, 21: 3, 22: 2,
}

# --------------------------------------------------------------------------- #
# Seeded passes: (reference, trip, boarding, alighting, passengers, status,
#                  created_minutes_ago, boarding_code, wallet_number)
# Active passes board ahead of the seeded bus; boarded passes are already on board.
# --------------------------------------------------------------------------- #
SEED_PASSES = [
    ("TH-SEED01", "t-jm1-01", "orlando-stadium", "park-station", 1, "active", 24, "4821", 1),
    ("TH-SEED02", "t-jm1-01", "maponya-mall", "ellis-park", 2, "active", 31, "5937", 2),
    ("TH-SEED03", "t-jm1-01", "thokoza-park", "park-station", 3, "boarded", 62, "6042", 3),
    ("TH-SEED04", "t-jm1-02", "joburg-theatre", "ellis-park", 2, "active", 22, "7158", 4),
    ("TH-SEED05", "t-jm1-02", "thokoza-park", "joburg-theatre", 1, "boarded", 58, "8263", 5),
    ("TH-SEED06", "t-jm2-01", "sandton-city", "park-station", 1, "active", 27, "9374", 6),
    ("TH-SEED07", "t-jm2-01", "pan-africa-mall", "rosebank-mall", 2, "boarded", 66, "1485", 7),
    ("TH-SEED08", "t-jm2-02", "joburg-theatre", "park-station", 2, "active", 35, "2596", 8),
    ("TH-SEED09", "t-jm2-02", "pan-africa-mall", "joburg-theatre", 5, "boarded", 74, "3607", 9),
    ("TH-SEED10", "t-jm3-01", "crown-mines", "park-station", 1, "active", 29, "4718", 10),
    ("TH-SEED11", "t-jm3-01", "clearwater-mall", "crown-mines", 3, "boarded", 71, "5829", 11),
    ("TH-SEED12", "t-hc1-01", "harrismith", "durban-beachfront", 2, "active", 40, "6931", 12),
    ("TH-SEED13", "t-hc1-01", "park-station", "pietermaritzburg", 8, "boarded", 85, "7042", 13),
    ("TH-SEED14", "t-hc2-01", "mokopane", "polokwane", 2, "active", 44, "8153", 14),
    ("TH-SEED15", "t-hc2-01", "park-station", "mokopane", 10, "boarded", 88, "9264", 15),
]

# Top-ups for seed wallets (all demo credits, today). Sums keep every balance >= 0.
SEED_TOPUPS = {
    1: [50],
    2: [50],
    4: [100],
    8: [20],
    9: [50],
    12: [100] * 7 + [50, 20, 20],
    13: [100] * 34 + [50, 20, 20],
    14: [100] * 5 + [20],
    15: [100] * 30 + [50, 20, 20],
}

# Seeded alerts: exact copy from docs/API.md section 7.
SEED_ALERTS = [
    {
        "id": "alert-001", "operator_id": "jozi-metro", "route_id": "jm1", "trip_id": None,
        "type": "delay", "severity": "warning", "title": "M1 northbound delays",
        "message": "Heavy traffic near Empire Road. Bus 412 is running about 8 minutes behind schedule.",
        "source": "operator", "created_minutes_ago": 12, "expires_minutes_from_now": 45,
    },
    {
        "id": "alert-002", "operator_id": "highveld-coaches", "route_id": "hc1", "trip_id": None,
        "type": "info", "severity": "info", "title": "Durban coach departs from Bay 4",
        "message": (
            "Today's 09:30 Johannesburg → Durban service leaves from Bay 4 at Park Station. "
            "Please arrive 20 minutes early."
        ),
        "source": "operator", "created_minutes_ago": 35, "expires_minutes_from_now": 120,
    },
    {
        "id": "alert-003", "operator_id": "jozi-metro", "route_id": "jm3", "trip_id": None,
        "type": "diversion", "severity": "warning", "title": "Roadworks near Crown Mines",
        "message": (
            "The Crown Mines stop has moved 150 m east along Main Reef Road. "
            "Follow the yellow signs."
        ),
        "source": "operator", "created_minutes_ago": 48, "expires_minutes_from_now": 180,
    },
]
