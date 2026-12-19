"""
SQLite database setup, automatic creation, and simulated Coimbatore bus dataset.

NOTE: All bus positions, passenger counts, departure ETAs, and schedules in this
module are SIMULATED sample data created for demonstration and testing purposes.
They are NOT live GPS or real-time TNSTC telemetry feeds.
"""

from __future__ import annotations

import os
import random
import sqlite3
from datetime import datetime, timezone
from typing import Any

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_DB_PATH = os.path.join(BASE_DIR, "bus_system.db")

# Simulated Coimbatore transit stops (major junctions & corridors)
SEED_STOPS: list[tuple[str, str, int]] = [
    ("Gandhipuram", "Central", 1),
    ("Town Hall", "Central", 1),
    ("Ukkadam", "South", 1),
    ("Railway Station", "Central", 1),
    ("RS Puram", "West", 1),
    ("Saibaba Colony", "North", 0),
    ("Thudiyalur", "North", 0),
    ("Peelamedu", "East", 1),
    ("Hope College", "East", 1),
    ("SITRA Airport", "East", 1),
    ("Singanallur", "East", 1),
    ("Ramanathapuram", "East", 0),
    ("Saravanampatti", "North-East", 0),
    ("Vadavalli", "West", 0),
    ("Marudhamalai", "West", 0),
    ("Kuniyamuthur", "South-West", 0),
    ("Podanur", "South", 0),
    ("Kovai Pudur", "South-West", 0),
    ("Sulur", "East", 0),
    ("Pollachi", "South", 0),
    ("Valparai", "South-Hills", 0),
]

# Routes: (route_code, route_name, corridor, distance_km, fare_inr, ordered_stops[(stop_name, mins_from_origin)])
SEED_ROUTES: list[dict[str, Any]] = [
    {
        "route_code": "R14-E",
        "route_name": "Gandhipuram – SITRA Airport",
        "corridor": "Avinashi Road Corridor",
        "distance_km": 11.2,
        "fare_inr": 15,
        "stops": [
            ("Gandhipuram", 0),
            ("Peelamedu", 12),
            ("Hope College", 19),
            ("SITRA Airport", 28),
        ],
    },
    {
        "route_code": "R14S-E",
        "route_name": "Gandhipuram – Sulur (via Airport)",
        "corridor": "Avinashi Road Corridor",
        "distance_km": 21.5,
        "fare_inr": 25,
        "stops": [
            ("Gandhipuram", 0),
            ("Peelamedu", 12),
            ("Hope College", 19),
            ("SITRA Airport", 28),
            ("Sulur", 48),
        ],
    },
    {
        "route_code": "R96-E",
        "route_name": "Gandhipuram – SITRA Airport (Express)",
        "corridor": "Trichy–Singanallur Express",
        "distance_km": 13.4,
        "fare_inr": 20,
        "stops": [
            ("Gandhipuram", 0),
            ("Ramanathapuram", 10),
            ("Singanallur", 17),
            ("Hope College", 24),
            ("SITRA Airport", 32),
        ],
    },
    {
        "route_code": "R70-W",
        "route_name": "Gandhipuram – Marudhamalai",
        "corridor": "Marudhamalai Road Corridor",
        "distance_km": 14.8,
        "fare_inr": 18,
        "stops": [
            ("Gandhipuram", 0),
            ("RS Puram", 10),
            ("Vadavalli", 24),
            ("Marudhamalai", 36),
        ],
    },
    {
        "route_code": "R1C-W",
        "route_name": "Railway Station – Marudhamalai",
        "corridor": "Marudhamalai Road Corridor",
        "distance_km": 15.6,
        "fare_inr": 20,
        "stops": [
            ("Railway Station", 0),
            ("Town Hall", 6),
            ("RS Puram", 15),
            ("Vadavalli", 28),
            ("Marudhamalai", 40),
        ],
    },
    {
        "route_code": "R45A-NE",
        "route_name": "Gandhipuram – Saravanampatti (via Peelamedu)",
        "corridor": "IT Tech Corridor",
        "distance_km": 11.5,
        "fare_inr": 15,
        "stops": [
            ("Gandhipuram", 0),
            ("Peelamedu", 11),
            ("Saravanampatti", 26),
        ],
    },
    {
        "route_code": "R45C-NE",
        "route_name": "Gandhipuram – Saravanampatti (via Saibaba Colony)",
        "corridor": "IT Tech Corridor",
        "distance_km": 12.1,
        "fare_inr": 16,
        "stops": [
            ("Gandhipuram", 0),
            ("Saibaba Colony", 11),
            ("Saravanampatti", 29),
        ],
    },
    {
        "route_code": "R111-NE",
        "route_name": "Ukkadam – Saravanampatti",
        "corridor": "Cross-City North-East",
        "distance_km": 16.4,
        "fare_inr": 22,
        "stops": [
            ("Ukkadam", 0),
            ("Town Hall", 6),
            ("Gandhipuram", 16),
            ("Saravanampatti", 42),
        ],
    },
    {
        "route_code": "RS12-E",
        "route_name": "Gandhipuram – Singanallur",
        "corridor": "Trichy Road Corridor",
        "distance_km": 9.2,
        "fare_inr": 14,
        "stops": [
            ("Gandhipuram", 0),
            ("Railway Station", 8),
            ("Ramanathapuram", 16),
            ("Singanallur", 24),
        ],
    },
    {
        "route_code": "R101-E",
        "route_name": "Singanallur – SITRA Airport",
        "corridor": "Ring Connector East",
        "distance_km": 7.4,
        "fare_inr": 12,
        "stops": [
            ("Singanallur", 0),
            ("Hope College", 9),
            ("SITRA Airport", 18),
        ],
    },
    {
        "route_code": "R3A-S",
        "route_name": "Gandhipuram – Ukkadam",
        "corridor": "Central–South Spine",
        "distance_km": 5.8,
        "fare_inr": 10,
        "stops": [
            ("Gandhipuram", 0),
            ("Railway Station", 7),
            ("Town Hall", 12),
            ("Ukkadam", 18),
        ],
    },
    {
        "route_code": "R3B-S",
        "route_name": "Gandhipuram – Podanur",
        "corridor": "Central–South Spine",
        "distance_km": 11.8,
        "fare_inr": 16,
        "stops": [
            ("Gandhipuram", 0),
            ("Town Hall", 10),
            ("Ukkadam", 17),
            ("Podanur", 32),
        ],
    },
    {
        "route_code": "R90A-SW",
        "route_name": "Gandhipuram – Kovai Pudur",
        "corridor": "Palakkad Road Corridor",
        "distance_km": 15.2,
        "fare_inr": 20,
        "stops": [
            ("Gandhipuram", 0),
            ("Town Hall", 10),
            ("Ukkadam", 17),
            ("Kuniyamuthur", 28),
            ("Kovai Pudur", 38),
        ],
    },
    {
        "route_code": "R90B-SW",
        "route_name": "Ukkadam – Kovai Pudur",
        "corridor": "Palakkad Road Corridor",
        "distance_km": 9.6,
        "fare_inr": 14,
        "stops": [
            ("Ukkadam", 0),
            ("Kuniyamuthur", 11),
            ("Kovai Pudur", 22),
        ],
    },
    {
        "route_code": "R4-N",
        "route_name": "Gandhipuram – Thudiyalur",
        "corridor": "Mettupalayam Road Corridor",
        "distance_km": 10.4,
        "fare_inr": 14,
        "stops": [
            ("Gandhipuram", 0),
            ("Saibaba Colony", 10),
            ("Thudiyalur", 25),
        ],
    },
    {
        "route_code": "R4D-N",
        "route_name": "Ukkadam – Thudiyalur",
        "corridor": "Mettupalayam Road Corridor",
        "distance_km": 14.2,
        "fare_inr": 18,
        "stops": [
            ("Ukkadam", 0),
            ("Town Hall", 6),
            ("RS Puram", 14),
            ("Saibaba Colony", 22),
            ("Thudiyalur", 36),
        ],
    },
    {
        "route_code": "R14-R",
        "route_name": "SITRA Airport – Gandhipuram",
        "corridor": "Avinashi Road Corridor",
        "distance_km": 11.2,
        "fare_inr": 15,
        "stops": [
            ("SITRA Airport", 0),
            ("Hope College", 9),
            ("Peelamedu", 16),
            ("Gandhipuram", 28),
        ],
    },
    {
        "route_code": "R70-R",
        "route_name": "Marudhamalai – Gandhipuram",
        "corridor": "Marudhamalai Road Corridor",
        "distance_km": 14.8,
        "fare_inr": 18,
        "stops": [
            ("Marudhamalai", 0),
            ("Vadavalli", 12),
            ("RS Puram", 26),
            ("Gandhipuram", 36),
        ],
    },
    {
        "route_code": "R3-R",
        "route_name": "Ukkadam – Gandhipuram",
        "corridor": "Central–South Spine",
        "distance_km": 5.8,
        "fare_inr": 10,
        "stops": [
            ("Ukkadam", 0),
            ("Town Hall", 6),
            ("Railway Station", 11),
            ("Gandhipuram", 18),
        ],
    },
    {
        "route_code": "RS12-R",
        "route_name": "Singanallur – Gandhipuram",
        "corridor": "Trichy Road Corridor",
        "distance_km": 9.2,
        "fare_inr": 14,
        "stops": [
            ("Singanallur", 0),
            ("Ramanathapuram", 8),
            ("Railway Station", 16),
            ("Gandhipuram", 24),
        ],
    },
    {
        "route_code": "RV1-H",
        "route_name": "Pollachi – Valparai (Ghat Route)",
        "corridor": "Anamalai Hill Corridor",
        "distance_km": 64.0,
        "fare_inr": 65,
        "stops": [
            ("Pollachi", 0),
            ("Valparai", 110),
        ],
    },
]

# Buses: (bus_number, route_code, bus_type, capacity, passenger_count, next_departure_mins)
# Carefully tuned so the default simulated state showcases every crowd level and scenario:
# - Gandhipuram -> SITRA Airport: next 2 direct (14A, 14B) are FULL -> triggers later direct (96A) & transfer (S12 -> 101)
# - Gandhipuram -> Thudiyalur: next 2 direct (4A, 4B) are FULL -> triggers 1-transfer (3B -> 4D via Town Hall)
# - Gandhipuram -> Marudhamalai: normal direct recommendation (70B Low beats 70A High)
# - Pollachi -> Valparai: both buses FULL, no transfer -> "no suitable alternative exists"
SEED_BUSES: list[tuple[str, str, str, int, int, int]] = [
    ("14A", "R14-E", "Ordinary", 60, 56, 3),        # 93.3% Full
    ("14B", "R14S-E", "Deluxe", 60, 54, 7),         # 90.0% Full
    ("96A", "R96-E", "Express", 55, 14, 14),        # 25.5% Low (alternative direct!)
    ("70A", "R70-W", "Ordinary", 60, 48, 4),        # 80.0% High
    ("70B", "R70-W", "Low-Floor", 60, 16, 10),      # 26.7% Low
    ("1C", "R1C-W", "Deluxe", 55, 28, 8),           # 50.9% Medium
    ("45A", "R45A-NE", "Ordinary", 60, 55, 5),      # 91.7% Full
    ("45C", "R45C-NE", "Low-Floor", 60, 31, 11),    # 51.7% Medium
    ("111", "R111-NE", "Deluxe", 60, 15, 16),       # 25.0% Low
    ("S12", "RS12-E", "Low-Floor", 55, 12, 5),      # 21.8% Low
    ("101", "R101-E", "Ordinary", 50, 18, 15),      # 36.0% Medium
    ("3A", "R3A-S", "Ordinary", 60, 44, 2),         # 73.3% High
    ("3B", "R3B-S", "Deluxe", 60, 20, 9),           # 33.3% Medium
    ("90A", "R90A-SW", "Ordinary", 60, 38, 6),      # 63.3% High
    ("90B", "R90B-SW", "Ordinary", 50, 10, 12),     # 20.0% Low
    ("4A", "R4-N", "Ordinary", 60, 57, 4),          # 95.0% Full
    ("4B", "R4-N", "Ordinary", 60, 53, 9),          # 88.3% Full
    ("4D", "R4D-N", "Deluxe", 55, 24, 15),          # 43.6% Medium
    ("14R", "R14-R", "Ordinary", 60, 22, 6),        # 36.7% Medium
    ("70R", "R70-R", "Low-Floor", 60, 34, 8),       # 56.7% Medium
    ("3R", "R3-R", "Ordinary", 60, 14, 4),          # 23.3% Low
    ("S12R", "RS12-R", "Deluxe", 55, 40, 7),        # 72.7% High
    ("V1", "RV1-H", "Ghat Express", 45, 43, 10),    # 95.6% Full
    ("V2", "RV1-H", "Ghat Ordinary", 45, 41, 25),   # 91.1% Full
]


def utc_now_iso() -> str:
    """Return current UTC timestamp as ISO-8601 string."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def get_connection(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Open a SQLite connection with row dictionary access and FK enforcement."""
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def create_schema(conn: sqlite3.Connection) -> None:
    """Create database tables if they do not already exist."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS stops (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            zone TEXT NOT NULL,
            is_hub INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS routes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            route_code TEXT NOT NULL UNIQUE,
            route_name TEXT NOT NULL,
            corridor TEXT NOT NULL,
            origin TEXT NOT NULL,
            destination TEXT NOT NULL,
            estimated_duration_mins INTEGER NOT NULL,
            distance_km REAL NOT NULL,
            fare_inr INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS route_stops (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            route_id INTEGER NOT NULL,
            stop_id INTEGER NOT NULL,
            stop_order INTEGER NOT NULL,
            minutes_from_origin INTEGER NOT NULL,
            FOREIGN KEY (route_id) REFERENCES routes(id) ON DELETE CASCADE,
            FOREIGN KEY (stop_id) REFERENCES stops(id) ON DELETE CASCADE,
            UNIQUE (route_id, stop_order)
        );

        CREATE TABLE IF NOT EXISTS buses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bus_number TEXT NOT NULL UNIQUE,
            route_id INTEGER NOT NULL,
            bus_type TEXT NOT NULL,
            capacity INTEGER NOT NULL CHECK (capacity > 0),
            passenger_count INTEGER NOT NULL CHECK (passenger_count >= 0),
            next_departure_mins INTEGER NOT NULL CHECK (next_departure_mins >= 0),
            is_simulated INTEGER NOT NULL DEFAULT 1,
            last_updated TEXT NOT NULL,
            FOREIGN KEY (route_id) REFERENCES routes(id) ON DELETE CASCADE
        );
        """
    )


def seed_data(conn: sqlite3.Connection) -> None:
    """Populate stops, routes, route_stops, and buses with simulated Coimbatore data."""
    now = utc_now_iso()

    stop_ids: dict[str, int] = {}
    for name, zone, is_hub in SEED_STOPS:
        cur = conn.execute(
            "INSERT INTO stops (name, zone, is_hub) VALUES (?, ?, ?)",
            (name, zone, is_hub),
        )
        stop_ids[name] = int(cur.lastrowid)

    route_ids: dict[str, int] = {}
    for route in SEED_ROUTES:
        stops = route["stops"]
        origin = stops[0][0]
        destination = stops[-1][0]
        est_duration = stops[-1][1]
        cur = conn.execute(
            """
            INSERT INTO routes (
                route_code, route_name, corridor, origin, destination,
                estimated_duration_mins, distance_km, fare_inr
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                route["route_code"],
                route["route_name"],
                route["corridor"],
                origin,
                destination,
                est_duration,
                route["distance_km"],
                route["fare_inr"],
            ),
        )
        rid = int(cur.lastrowid)
        route_ids[route["route_code"]] = rid

        for order_idx, (stop_name, mins) in enumerate(stops):
            conn.execute(
                """
                INSERT INTO route_stops (route_id, stop_id, stop_order, minutes_from_origin)
                VALUES (?, ?, ?, ?)
                """,
                (rid, stop_ids[stop_name], order_idx, mins),
            )

    for bus_number, route_code, bus_type, capacity, pax, dep_mins in SEED_BUSES:
        conn.execute(
            """
            INSERT INTO buses (
                bus_number, route_id, bus_type, capacity, passenger_count,
                next_departure_mins, is_simulated, last_updated
            )
            VALUES (?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (bus_number, route_ids[route_code], bus_type, capacity, pax, dep_mins, now),
        )


def init_db(db_path: str = DEFAULT_DB_PATH) -> None:
    """Ensure SQLite database schema exists and seed sample data if empty."""
    conn = get_connection(db_path)
    try:
        create_schema(conn)
        count = conn.execute("SELECT COUNT(*) FROM buses").fetchone()[0]
        if count == 0:
            seed_data(conn)
        conn.commit()
    finally:
        conn.close()


def reset_db(db_path: str = DEFAULT_DB_PATH) -> None:
    """Reset the database back to the default simulated Coimbatore sample dataset."""
    conn = get_connection(db_path)
    try:
        create_schema(conn)
        conn.execute("DELETE FROM buses")
        conn.execute("DELETE FROM route_stops")
        conn.execute("DELETE FROM routes")
        conn.execute("DELETE FROM stops")
        seed_data(conn)
        conn.commit()
    finally:
        conn.close()


def fetch_all_stops(db_path: str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """Return all bus stops sorted alphabetically (hubs marked)."""
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT id, name, zone, is_hub FROM stops ORDER BY name ASC"
        ).fetchall()
        return [
            {
                "id": r["id"],
                "name": r["name"],
                "zone": r["zone"],
                "is_hub": bool(r["is_hub"]),
            }
            for r in rows
        ]
    finally:
        conn.close()


def fetch_all_buses_raw(db_path: str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """Return all buses joined with route metadata and ordered stop timelines."""
    conn = get_connection(db_path)
    try:
        bus_rows = conn.execute(
            """
            SELECT
                b.id,
                b.bus_number,
                b.bus_type,
                b.capacity,
                b.passenger_count,
                b.next_departure_mins,
                b.is_simulated,
                b.last_updated,
                r.id AS route_id,
                r.route_code,
                r.route_name,
                r.corridor,
                r.origin,
                r.destination,
                r.estimated_duration_mins,
                r.distance_km,
                r.fare_inr
            FROM buses b
            JOIN routes r ON r.id = b.route_id
            ORDER BY b.next_departure_mins ASC, b.bus_number ASC
            """
        ).fetchall()

        stop_rows = conn.execute(
            """
            SELECT
                rs.route_id,
                rs.stop_order,
                rs.minutes_from_origin,
                s.name AS stop_name,
                s.zone,
                s.is_hub
            FROM route_stops rs
            JOIN stops s ON s.id = rs.stop_id
            ORDER BY rs.route_id ASC, rs.stop_order ASC
            """
        ).fetchall()

        stops_by_route: dict[int, list[dict[str, Any]]] = {}
        for sr in stop_rows:
            stops_by_route.setdefault(sr["route_id"], []).append(
                {
                    "name": sr["stop_name"],
                    "zone": sr["zone"],
                    "is_hub": bool(sr["is_hub"]),
                    "stop_order": sr["stop_order"],
                    "minutes_from_origin": sr["minutes_from_origin"],
                }
            )

        buses: list[dict[str, Any]] = []
        for br in bus_rows:
            stops = stops_by_route.get(br["route_id"], [])
            buses.append(
                {
                    "id": br["id"],
                    "bus_number": br["bus_number"],
                    "bus_type": br["bus_type"],
                    "capacity": br["capacity"],
                    "passenger_count": br["passenger_count"],
                    "next_departure_mins": br["next_departure_mins"],
                    "is_simulated": bool(br["is_simulated"]),
                    "last_updated": br["last_updated"],
                    "route_id": br["route_id"],
                    "route_code": br["route_code"],
                    "route_name": br["route_name"],
                    "corridor": br["corridor"],
                    "origin": br["origin"],
                    "destination": br["destination"],
                    "estimated_duration_mins": br["estimated_duration_mins"],
                    "distance_km": br["distance_km"],
                    "fare_inr": br["fare_inr"],
                    "stops": stops,
                }
            )
        return buses
    finally:
        conn.close()


def fetch_bus_raw_by_id(bus_id: int, db_path: str = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    """Return a single bus with route and stop details, or None if not found."""
    for bus in fetch_all_buses_raw(db_path):
        if bus["id"] == bus_id:
            return bus
    return None


def update_bus_passenger_count(
    bus_id: int, passenger_count: int, db_path: str = DEFAULT_DB_PATH
) -> dict[str, Any] | None:
    """Update passenger_count for a bus after validating capacity constraints."""
    conn = get_connection(db_path)
    try:
        row = conn.execute(
            "SELECT id, capacity FROM buses WHERE id = ?", (bus_id,)
        ).fetchone()
        if row is None:
            return None

        capacity = int(row["capacity"])
        if passenger_count < 0 or passenger_count > capacity:
            raise ValueError(
                f"Passenger count must be between 0 and capacity ({capacity})."
            )

        now = utc_now_iso()
        conn.execute(
            "UPDATE buses SET passenger_count = ?, last_updated = ? WHERE id = ?",
            (passenger_count, now, bus_id),
        )
        conn.commit()
    finally:
        conn.close()

    return fetch_bus_raw_by_id(bus_id, db_path)


def simulate_crowd_shift(db_path: str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    """
    Simulate realistic boarding/alighting changes across all buses.
    Strictly simulated data for testing crowd detection and route switching.
    """
    conn = get_connection(db_path)
    try:
        rows = conn.execute(
            "SELECT id, capacity, passenger_count FROM buses"
        ).fetchall()
        now = utc_now_iso()
        for r in rows:
            cap = int(r["capacity"])
            current = int(r["passenger_count"])
            delta = random.randint(-18, 18)
            updated = max(0, min(cap, current + delta))
            conn.execute(
                "UPDATE buses SET passenger_count = ?, last_updated = ? WHERE id = ?",
                (updated, now, r["id"]),
            )
        conn.commit()
    finally:
        conn.close()

    return fetch_all_buses_raw(db_path)
