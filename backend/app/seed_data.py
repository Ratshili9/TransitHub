"""Static demo data for TransitHub v0.2: Limpopo launch (fictional operators, stops, routes, drivers).

Everything here is demo data: operators, drivers, schedules, buses, ratings, bios,
ads and reports are fictional; coordinates are approximate South African locations.
Limpopo is the launch region; the other eight provinces are coming soon.
"""
from __future__ import annotations

FICTIONAL_NOTE = "Demo data: fictional operators, routes, drivers and schedules (Limpopo pilot)."

# --------------------------------------------------------------------------- #
# Regions: (id, name, status, sort_order) — all nine provinces, Limpopo live.
# --------------------------------------------------------------------------- #
REGIONS = [
    ("limpopo", "Limpopo", "live", 1),
    ("gauteng", "Gauteng", "coming_soon", 2),
    ("western-cape", "Western Cape", "coming_soon", 3),
    ("kwazulu-natal", "KwaZulu-Natal", "coming_soon", 4),
    ("eastern-cape", "Eastern Cape", "coming_soon", 5),
    ("free-state", "Free State", "coming_soon", 6),
    ("mpumalanga", "Mpumalanga", "coming_soon", 7),
    ("north-west", "North West", "coming_soon", 8),
    ("northern-cape", "Northern Cape", "coming_soon", 9),
]

# --------------------------------------------------------------------------- #
# Operators (access codes are demo-only, rotatable via the Admin console).
# --------------------------------------------------------------------------- #
OPERATORS = [
    {
        "id": "polokwane-metro",
        "name": "Polokwane Metro",
        "short_name": "Polokwane Metro",
        "tagline": "Your everyday Polokwane city bus",
        "color": "#0E6B4F",
        "kind": "local",
        "description": (
            "Polokwane's community bus company, running reliable local routes across the "
            "city and surrounding communities since 2018."
        ),
        "operating_area": "Polokwane & Capricorn",
        "province": "Limpopo",
        "since": 2018,
        "rating": 4.8,
        "status": "active",
        "access_code": "PM-7K4Q2X",
        "on_time_percent": 92,
        "sort_order": 1,
    },
    {
        "id": "limpopo-coaches",
        "name": "Limpopo Coaches",
        "short_name": "Limpopo Coaches",
        "tagline": "Connecting Limpopo to Gauteng and beyond",
        "color": "#4B3FC2",
        "kind": "long_distance",
        "description": (
            "Intercity coaches linking Polokwane with Pretoria, Johannesburg and towns "
            "across Limpopo since 2014."
        ),
        "operating_area": "Limpopo & Gauteng",
        "province": "Limpopo",
        "since": 2014,
        "rating": 4.7,
        "status": "active",
        "access_code": "LC-9T2M8V",
        "on_time_percent": 88,
        "sort_order": 2,
    },
]

LONG_DISTANCE_BOOKING_NOTE = "Seat reservations open in Phase 2 — buy at the counter for now."

# --------------------------------------------------------------------------- #
# Stops: (id, name, area, lat, lng)
# --------------------------------------------------------------------------- #
STOPS = [
    ("polokwane-cbd", "Polokwane CBD", "Polokwane Central", -23.9045, 29.4689),
    ("flora-park", "Flora Park", "Flora Park", -23.8950, 29.4450),
    ("seshego", "Seshego Circle", "Seshego", -23.8360, 29.3960),
    ("mankweng-hospital", "Mankweng Hospital", "Mankweng", -23.8800, 29.6850),
    ("university-of-limpopo", "University of Limpopo", "Mankweng (Turfloop)", -23.8870, 29.7380),
    ("bendor-park", "Bendor Park", "Bendor", -23.8885, 29.4665),
    ("thornhill", "Thornhill Estate", "Thornhill", -23.8780, 29.4870),
    ("mall-of-the-north", "Mall of the North", "Bendor Ext 11", -23.8672, 29.5015),
    ("savannah-mall", "Savannah Mall", "Polokwane South", -23.9170, 29.4560),
    ("chuniespoort", "Chuniespoort", "Chuniespoort", -24.2700, 29.5100),
    ("lebowakgomo", "Lebowakgomo", "Lebowakgomo", -24.3060, 29.5820),
    ("mokopane", "Mokopane", "Mokopane", -24.1940, 29.0100),
    ("bela-bela", "Bela-Bela", "Bela-Bela", -24.8850, 28.2930),
    ("pretoria-station", "Pretoria Station", "Pretoria CBD", -25.7480, 28.1880),
    ("park-station", "Johannesburg Park Station", "Johannesburg CBD", -26.1970, 28.0415),
    ("haenertsburg", "Haenertsburg", "Magoebaskloof", -23.9400, 29.9400),
    ("tzaneen", "Tzaneen", "Tzaneen", -23.8330, 30.1630),
    ("giyani", "Giyani", "Giyani", -23.3020, 30.7180),
    ("makhado", "Makhado (Louis Trichardt)", "Makhado", -23.0460, 29.9040),
    ("musina", "Musina", "Musina", -22.3480, 29.9990),
]

# --------------------------------------------------------------------------- #
# Routes: path items are stop ids (strings) or (lat, lng) waypoints. Stops are
# always vertices of the path, in travel order. `via` is derived from the stops.
# --------------------------------------------------------------------------- #
ROUTES = [
    {
        "id": "lp1",
        "code": "LP1",
        "name": "Polokwane – Seshego – Mankweng",
        "kind": "local",
        "operator_id": "polokwane-metro",
        "fare_credits": 15,
        "color": "#0E6B4F",
        "frequency_minutes": 15,
        "headway_text": "Every 15 min",
        "operates": "Mon–Sun · 05:30–21:30",
        "days": "Monday – Sunday",
        "first_bus": "05:30",
        "last_bus": "21:30",
        "duration_minutes": 55,
        "sim_duration_seconds": 420,
        "on_time_percent": 89,
        "description": (
            "A busy cross-town link from Polokwane CBD through Seshego to Mankweng and the "
            "University of Limpopo. Handy for commuters, students and market days."
        ),
        "path": [
            "polokwane-cbd", (-23.8995, 29.4550), "flora-park", (-23.8800, 29.4350),
            (-23.8620, 29.4150), (-23.8480, 29.4040), "seshego", (-23.8400, 29.4400),
            (-23.8420, 29.4900), (-23.8500, 29.5500), (-23.8650, 29.6200),
            "mankweng-hospital", (-23.8840, 29.7100), "university-of-limpopo",
        ],
    },
    {
        "id": "lp2",
        "code": "LP2",
        "name": "Polokwane – Bendor – Mall of the North",
        "kind": "local",
        "operator_id": "polokwane-metro",
        "fare_credits": 12,
        "color": "#B45309",
        "frequency_minutes": 12,
        "headway_text": "Every 12 min",
        "operates": "Mon–Sun · 05:45–21:00",
        "days": "Monday – Sunday",
        "first_bus": "05:45",
        "last_bus": "21:00",
        "duration_minutes": 34,
        "sim_duration_seconds": 360,
        "on_time_percent": 93,
        "description": (
            "A quick crosstown hop from Polokwane CBD through Bendor and Thornhill to Mall of "
            "the North. Good for work, shopping and hospital visits."
        ),
        "path": [
            "polokwane-cbd", (-23.8970, 29.4670), (-23.8920, 29.4660), "bendor-park",
            (-23.8820, 29.4770), "thornhill", (-23.8720, 29.4900), "mall-of-the-north",
        ],
    },
    {
        "id": "lp3",
        "code": "LP3",
        "name": "Polokwane – Chuniespoort – Lebowakgomo",
        "kind": "local",
        "operator_id": "polokwane-metro",
        "fare_credits": 16,
        "color": "#2F6FA8",
        "frequency_minutes": 25,
        "headway_text": "Every 25 min",
        "operates": "Mon–Fri · 05:45–19:30",
        "days": "Monday – Friday",
        "first_bus": "05:45",
        "last_bus": "19:30",
        "duration_minutes": 48,
        "sim_duration_seconds": 390,
        "on_time_percent": 94,
        "description": (
            "Links Polokwane CBD with the south-eastern communities of Chuniespoort and "
            "Lebowakgomo. A reliable option for work and school trips."
        ),
        "path": [
            "polokwane-cbd", (-23.9100, 29.4640), "savannah-mall", (-23.9400, 29.4750),
            (-23.9900, 29.4900), (-24.0600, 29.4900), (-24.1400, 29.4850),
            (-24.2100, 29.4950), "chuniespoort", (-24.2920, 29.5500), "lebowakgomo",
        ],
    },
    {
        "id": "lc1",
        "code": "LC1",
        "name": "Polokwane – Pretoria – Johannesburg",
        "kind": "long_distance",
        "operator_id": "limpopo-coaches",
        "fare_credits": 380,
        "color": "#4B3FC2",
        "frequency_minutes": None,
        "headway_text": "3 departures daily",
        "operates": "Daily · 06:00, 09:00, 14:00",
        "days": "Monday – Sunday",
        "first_bus": "06:00",
        "last_bus": "14:00",
        "duration_minutes": 330,
        "sim_duration_seconds": 900,
        "on_time_percent": 88,
        "description": (
            "Our flagship intercity coach from Polokwane to Pretoria and Johannesburg. "
            "Reserved seats, luggage space and a rest stop on the way — book at the counter for now."
        ),
        "path": [
            "polokwane-cbd", (-23.9800, 29.3000), (-24.1000, 29.1200), "mokopane",
            (-24.4000, 28.7500), (-24.6000, 28.5500), "bela-bela", (-25.1000, 28.2000),
            (-25.3500, 28.1500), (-25.5500, 28.1600), "pretoria-station",
            (-25.9000, 28.1200), (-26.0500, 28.0600), "park-station",
        ],
    },
    {
        "id": "lc2",
        "code": "LC2",
        "name": "Polokwane – Tzaneen – Giyani",
        "kind": "long_distance",
        "operator_id": "limpopo-coaches",
        "fare_credits": 220,
        "color": "#B0463C",
        "frequency_minutes": None,
        "headway_text": "3 departures daily",
        "operates": "Daily · 06:30, 10:00, 15:30",
        "days": "Monday – Sunday",
        "first_bus": "06:30",
        "last_bus": "15:30",
        "duration_minutes": 210,
        "sim_duration_seconds": 840,
        "on_time_percent": 86,
        "description": (
            "Travel east through the Magoebaskloof mountains to Tzaneen and on to Giyani. "
            "Booking is at the counter for now."
        ),
        "path": [
            "polokwane-cbd", (-23.9100, 29.6200), (-23.9200, 29.8000), "haenertsburg",
            (-23.8800, 30.0500), "tzaneen", (-23.7000, 30.2500), (-23.5500, 30.4500),
            (-23.4000, 30.6000), "giyani",
        ],
    },
    {
        "id": "lc3",
        "code": "LC3",
        "name": "Polokwane – Makhado – Musina",
        "kind": "long_distance",
        "operator_id": "limpopo-coaches",
        "fare_credits": 260,
        "color": "#0F766E",
        "frequency_minutes": None,
        "headway_text": "3 departures daily",
        "operates": "Daily · 06:15, 10:30, 15:00",
        "days": "Monday – Sunday",
        "first_bus": "06:15",
        "last_bus": "15:00",
        "duration_minutes": 180,
        "sim_duration_seconds": 780,
        "on_time_percent": 87,
        "description": (
            "Follow the N1 north through Makhado to Musina, gateway to the far north. "
            "Booking is at the counter for now."
        ),
        "path": [
            "polokwane-cbd", (-23.7500, 29.5500), (-23.5500, 29.6500), (-23.3500, 29.7500),
            (-23.2000, 29.8500), "makhado", (-22.8500, 29.9200), (-22.6500, 29.9500),
            (-22.5000, 29.9800), "musina",
        ],
    },
]

# --------------------------------------------------------------------------- #
# Drivers: (id, name, operator_id, experience_years, rating, languages, code, bio, sort_order)
# Codes are demo-only 6-digit sign-in codes; all status "active".
# --------------------------------------------------------------------------- #
DRIVERS = [
    ("drv-tebogo", "Tebogo Mokoena", "polokwane-metro", 9, 4.8, ["Sepedi", "English"], "412806",
     "Born in Seshego, Tebogo has driven the Seshego–Mankweng route for nine years and knows every stop by name.", 1),
    ("drv-masingita", "Masingita Mabasa", "polokwane-metro", 6, 4.9, ["Xitsonga", "English"], "430917",
     "Masingita grew up in Mankweng and enjoys helping first-time riders find their stop.", 2),
    ("drv-thoriso", "Thoriso Baloyi", "polokwane-metro", 11, 4.7, ["Sepedi", "English"], "508221",
     "Eleven years behind the wheel in Polokwane; Thoriso's route is a favourite with shoppers heading to Mall of the North.", 3),
    ("drv-rendani", "Rendani Munyai", "polokwane-metro", 4, 4.6, ["Tshivenda", "Sepedi", "English"], "527640",
     "Rendani is one of our newer drivers, known for a calm, steady ride through Bendor and Thornhill.", 4),
    ("drv-ntsako", "Ntsako Chauke", "polokwane-metro", 8, 4.8, ["Xitsonga", "English"], "614308",
     "Ntsako has driven the Lebowakgomo road for eight years and never misses a Chuniespoort pickup.", 5),
    ("drv-kgaugelo", "Kgaugelo Mphahlele", "limpopo-coaches", 14, 4.9, ["Sepedi", "English", "Afrikaans"], "620451",
     "Fourteen years on the N1 between Polokwane, Pretoria and Johannesburg. Ask him about the best biltong stop.", 6),
    ("drv-mpho", "Mpho Ramovha", "limpopo-coaches", 7, 4.7, ["Tshivenda", "English"], "738512",
     "Mpho loves the mountain route to Tzaneen and Giyani and greets every passenger by name.", 7),
    ("drv-tshilidzi", "Tshilidzi Mudau", "limpopo-coaches", 12, 4.8, ["Tshivenda", "English"], "752903",
     "Twelve years driving the far-north route to Makhado and Musina; famous for a smooth, punctual trip.", 8),
]

# --------------------------------------------------------------------------- #
# Trips: (trip_id, route_id, bus_id, bus_label, registration, driver_id, capacity, progress, crowding, sort_order)
# All 8 start running; started_at = seed_now - progress * sim_duration_seconds.
# --------------------------------------------------------------------------- #
TRIPS = [
    ("t-lp1-01", "lp1", "bus-lp-01", "Bus 101", "BF 12 AB L", "drv-tebogo", 45, 0.05, "standing", 1),
    ("t-lp1-02", "lp1", "bus-lp-02", "Bus 108", "BF 34 CD L", "drv-masingita", 45, 0.55, "seats", 2),
    ("t-lp2-01", "lp2", "bus-lp-03", "Bus 205", "BJ 56 EF L", "drv-thoriso", 40, 0.20, "seats", 3),
    ("t-lp2-02", "lp2", "bus-lp-04", "Bus 219", "BJ 78 GH L", "drv-rendani", 40, 0.70, "standing", 4),
    ("t-lp3-01", "lp3", "bus-lp-05", "Bus 301", "BK 90 JK L", "drv-ntsako", 45, 0.40, "full", 5),
    ("t-lc1-01", "lc1", "bus-lc-01", "Coach 501", "BM 21 LM L", "drv-kgaugelo", 48, 0.30, "seats", 6),
    ("t-lc2-01", "lc2", "bus-lc-02", "Coach 507", "BM 43 NP L", "drv-mpho", 48, 0.65, "standing", 7),
    ("t-lc3-01", "lc3", "bus-lc-03", "Coach 515", "BN 65 QR L", "drv-tshilidzi", 48, 0.45, "seats", 8),
]

# Current-run walk-ups per trip: (boardings, alightings).
# onboard = boarded pass pax + boardings - alightings must hit docs/API-V0.2.md section 7.6.
TRIP_WALKUPS = {
    "t-lp1-01": (38, 5),
    "t-lp1-02": (12, 1),
    "t-lp2-01": (9, 2),
    "t-lp2-02": (26, 5),
    "t-lp3-01": (44, 2),
    "t-lc1-01": (20, 0),
    "t-lc2-01": (30, 0),
    "t-lc3-01": (15, 2),
}

# Walk-up boardings spread over the day: trip -> [(SAST hour, passengers), ...]
WALKUP_SCHEDULE = {
    "t-lp1-01": [(6, 10), (7, 12), (8, 8), (16, 5), (17, 3)],
    "t-lp1-02": [(7, 4), (8, 3), (16, 3), (17, 2)],
    "t-lp2-01": [(6, 3), (7, 3), (16, 2), (17, 1)],
    "t-lp2-02": [(7, 8), (8, 6), (16, 6), (17, 6)],
    "t-lp3-01": [(6, 8), (7, 12), (8, 8), (15, 4), (16, 6), (17, 6)],
    "t-lc1-01": [(6, 8), (7, 5), (9, 3), (14, 4)],
    "t-lc2-01": [(6, 6), (7, 5), (10, 4), (11, 5), (15, 5), (16, 5)],
    "t-lc3-01": [(6, 5), (7, 4), (9, 3), (14, 3)],
}

# Target walk-up boardings by SAST hour for Polokwane Metro (commuter curve:
# morning peak 06-08, quieter midday, rising 16-18). Filler rows top up each hour;
# pass boardings count towards the hour too. Sum = 292 (seeded demo total).
PM_HOURLY_TARGET = {
    5: 6, 6: 30, 7: 48, 8: 32, 9: 12, 10: 10, 11: 8, 12: 10, 13: 8, 14: 10,
    15: 18, 16: 30, 17: 34, 18: 18, 19: 8, 20: 5, 21: 3, 22: 2,
}

# --------------------------------------------------------------------------- #
# Seeded passes: (reference, trip, boarding, alighting, passengers, status,
#                  created_minutes_ago, boarding_code, wallet_number)
# 22 passes: 12 for Polokwane Metro (7 active + 5 boarded), 10 for Limpopo Coaches
# (6 active + 4 boarded). Boarded pax per trip match section 7.6.
# --------------------------------------------------------------------------- #
SEED_PASSES = [
    ("TH-SEED01", "t-lp1-01", "polokwane-cbd", "seshego", 3, "boarded", 62, "6042", 1),
    ("TH-SEED02", "t-lp1-01", "flora-park", "mankweng-hospital", 2, "active", 24, "5937", 2),
    ("TH-SEED03", "t-lp1-01", "seshego", "university-of-limpopo", 1, "active", 31, "4821", 3),
    ("TH-SEED04", "t-lp1-02", "polokwane-cbd", "seshego", 1, "boarded", 58, "5521", 4),
    ("TH-SEED05", "t-lp1-02", "flora-park", "university-of-limpopo", 2, "active", 22, "7310", 5),
    ("TH-SEED06", "t-lp2-01", "polokwane-cbd", "mall-of-the-north", 2, "boarded", 66, "8842", 6),
    ("TH-SEED07", "t-lp2-01", "bendor-park", "mall-of-the-north", 1, "active", 27, "2264", 7),
    ("TH-SEED08", "t-lp2-02", "polokwane-cbd", "mall-of-the-north", 2, "boarded", 74, "8103", 8),
    ("TH-SEED09", "t-lp2-02", "thornhill", "mall-of-the-north", 3, "boarded", 71, "5529", 9),
    ("TH-SEED10", "t-lp2-02", "bendor-park", "mall-of-the-north", 2, "active", 35, "3391", 10),
    ("TH-SEED11", "t-lp3-01", "polokwane-cbd", "lebowakgomo", 3, "boarded", 76, "1174", 11),
    ("TH-SEED12", "t-lp3-01", "savannah-mall", "lebowakgomo", 1, "active", 29, "6608", 12),
    ("TH-SEED13", "t-lc1-01", "polokwane-cbd", "park-station", 4, "boarded", 85, "2905", 13),
    ("TH-SEED14", "t-lc1-01", "mokopane", "park-station", 4, "boarded", 80, "7438", 14),
    ("TH-SEED15", "t-lc1-01", "bela-bela", "park-station", 2, "active", 40, "5026", 15),
    ("TH-SEED16", "t-lc1-01", "pretoria-station", "park-station", 1, "active", 44, "9184", 16),
    ("TH-SEED17", "t-lc2-01", "polokwane-cbd", "giyani", 6, "boarded", 88, "4703", 17),
    ("TH-SEED18", "t-lc2-01", "haenertsburg", "giyani", 4, "boarded", 82, "8327", 18),
    ("TH-SEED19", "t-lc2-01", "tzaneen", "giyani", 2, "active", 26, "1559", 19),
    ("TH-SEED20", "t-lc2-01", "polokwane-cbd", "tzaneen", 1, "active", 33, "6041", 20),
    ("TH-SEED21", "t-lc3-01", "polokwane-cbd", "musina", 4, "boarded", 68, "9862", 21),
    ("TH-SEED22", "t-lc3-01", "makhado", "musina", 2, "active", 37, "4118", 22),
]

# Top-ups for seed wallets (demo credits, today; 100/50/20 like the top-up API).
# Polokwane Metro (wallets 01-12) total 270. Limpopo Coaches (13-22) total 7890.
SEED_TOPUPS = {
    1: [50],
    2: [50],
    4: [100],
    8: [20],
    9: [50],
    13: [100] * 17,
    14: [100] * 14,
    15: [100] * 6 + [20, 20],
    16: [100, 100, 50, 20],
    17: [100] * 13 + [50, 20],
    18: [100] * 7 + [50, 20],
    19: [100] * 3 + [20],
    20: [100],
    21: [100] * 9 + [20],
    22: [100] * 4,
}

# Seeded alerts: exact copy from docs/API-V0.2.md section 7.8.
SEED_ALERTS = [
    {
        "id": "alert-001", "operator_id": "polokwane-metro", "route_id": "lp1", "trip_id": None,
        "type": "delay", "severity": "warning", "title": "N1 northbound delays",
        "message": "Heavy traffic near the Seshego turn-off. Bus 101 is running about 8 minutes behind schedule.",
        "source": "operator", "created_minutes_ago": 12, "expires_minutes_from_now": 45,
    },
    {
        "id": "alert-002", "operator_id": "limpopo-coaches", "route_id": "lc1", "trip_id": None,
        "type": "info", "severity": "info", "title": "Johannesburg coach departs from Bay 3",
        "message": (
            "Today's 09:00 Polokwane → Johannesburg service leaves from Bay 3 at Polokwane CBD. "
            "Please arrive 20 minutes early."
        ),
        "source": "operator", "created_minutes_ago": 35, "expires_minutes_from_now": 120,
    },
    {
        "id": "alert-003", "operator_id": "polokwane-metro", "route_id": "lp3", "trip_id": None,
        "type": "diversion", "severity": "warning", "title": "Roadworks near Chuniespoort",
        "message": "The Chuniespoort stop has moved 150 m east along the R37. Follow the yellow signs.",
        "source": "operator", "created_minutes_ago": 48, "expires_minutes_from_now": 180,
    },
]

# Seeded ads (2, both active, clearly fictional "Demo sponsor"). Offsets in minutes.
SEED_ADS = [
    {
        "id": "ad-001", "advertiser": "Baobab Mobile",
        "title": "Data that goes the distance",
        "body": "Grab a 5GB data bundle for the ride — from R49. Demo sponsor.",
        "cta_label": "See bundles", "cta_url": "https://example.com/baobab-mobile",
        "placement": "home_banner", "status": "active", "click_count": 0,
        "created_minutes_ago": 2885, "starts_minutes_ago": 1440, "ends_minutes_from_now": 43200,
    },
    {
        "id": "ad-002", "advertiser": "Sunrise Bakery Polokwane",
        "title": "Fresh from 05:00",
        "body": "Grab a breakfast bun before your bus. Two stores on Rissik Street. Demo sponsor.",
        "cta_label": "Find a store", "cta_url": "https://example.com/sunrise-bakery",
        "placement": "home_banner", "status": "active", "click_count": 0,
        "created_minutes_ago": 2880, "starts_minutes_ago": 1440, "ends_minutes_from_now": 43200,
    },
]

# Seeded rider reports (3): two for Polokwane Metro (one open, one resolved), one for
# Limpopo Coaches. Driver / operator / route / bus snapshots are derived from the trip.
SEED_REPORTS = [
    {
        "id": "report-seed-01", "reference": "RPT-SEED01", "category": "reckless_driving",
        "message": "The bus pulled out of Seshego Circle without indicating and braked hard at the next stop.",
        "status": "open", "created_minutes_ago": 35, "resolved_minutes_ago": None,
        "resolution_note": None, "trip_id": "t-lp1-01", "operator_id": "polokwane-metro",
    },
    {
        "id": "report-seed-02", "reference": "RPT-SEED02", "category": "rude_behaviour",
        "message": "The driver was dismissive when I asked whether this was the right bus for Mall of the North.",
        "status": "resolved", "created_minutes_ago": 180, "resolved_minutes_ago": 120,
        "resolution_note": "Spoke to the driver and reminded the team about customer-care standards.",
        "trip_id": "t-lp2-01", "operator_id": "polokwane-metro",
    },
    {
        "id": "report-seed-03", "reference": "RPT-SEED03", "category": "missed_stop",
        "message": "The coach drove straight past my stop without stopping, even though I was waiting with my pass.",
        "status": "open", "created_minutes_ago": 60, "resolved_minutes_ago": None,
        "resolution_note": None, "trip_id": "t-lc1-01", "operator_id": "limpopo-coaches",
    },
]
