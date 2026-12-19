"""
Smart Bus Crowd Detection and Alternative Route Recommendation System – Coimbatore.

Flask web server providing the public transit dashboard and REST API backed by
SQLite. All bus data, passenger counts, and schedules are SIMULATED sample data.
"""

from __future__ import annotations

import os
from typing import Any

from flask import Flask, jsonify, render_template, request

from database import (
    DEFAULT_DB_PATH,
    fetch_all_buses_raw,
    fetch_all_stops,
    fetch_bus_raw_by_id,
    init_db,
    reset_db,
    simulate_crowd_shift,
    update_bus_passenger_count,
)
from recommender import compute_fleet_summary, enrich_bus, recommend_routes

VALID_CROWD_LEVELS = {"low": "Low", "medium": "Medium", "high": "High", "full": "Full"}


def _get_enriched_buses(db_path: str) -> list[dict[str, Any]]:
    """Fetch all buses from SQLite and attach computed occupancy & crowd metadata."""
    return [enrich_bus(b) for b in fetch_all_buses_raw(db_path)]


def _filter_and_sort_buses(
    buses: list[dict[str, Any]],
    query: str = "",
    crowd_level: str = "",
    sort_by: str = "departure",
) -> list[dict[str, Any]]:
    """Filter bus list by text query / crowd level and apply requested sort order."""
    filtered = buses

    if query:
        q = query.strip().lower()
        filtered = [
            b
            for b in filtered
            if q in b["bus_number"].lower()
            or q in b["route_name"].lower()
            or q in b["corridor"].lower()
            or q in b["bus_type"].lower()
            or any(q in s["name"].lower() for s in b["stops"])
        ]

    if crowd_level and crowd_level.strip().lower() != "all":
        canonical = VALID_CROWD_LEVELS.get(crowd_level.strip().lower())
        if canonical:
            filtered = [b for b in filtered if b["crowd_level"] == canonical]

    if sort_by == "occupancy_asc":
        filtered = sorted(filtered, key=lambda b: (b["occupancy_pct"], b["next_departure_mins"]))
    elif sort_by == "occupancy_desc":
        filtered = sorted(filtered, key=lambda b: (-b["occupancy_pct"], b["next_departure_mins"]))
    elif sort_by == "bus_number":
        filtered = sorted(filtered, key=lambda b: b["bus_number"])
    else:  # default: departure
        filtered = sorted(filtered, key=lambda b: (b["next_departure_mins"], b["bus_number"]))

    return filtered


def create_app(db_path: str | None = None) -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(__name__)
    resolved_db_path = db_path or os.environ.get("BUS_DB_PATH", DEFAULT_DB_PATH)
    app.config["DB_PATH"] = resolved_db_path

    # Automatically create SQLite database and seed sample Coimbatore data
    init_db(resolved_db_path)

    @app.route("/")
    def index():
        """Serve the main responsive Coimbatore Smart Bus dashboard."""
        stops = fetch_all_stops(app.config["DB_PATH"])
        return render_template("index.html", stops=stops)

    @app.route("/api/health", methods=["GET"])
    def health():
        return jsonify(
            {
                "status": "ok",
                "app": "Smart Bus Crowd Detection and Alternative Route Recommendation System – Coimbatore",
                "simulated_data": True,
            }
        )

    @app.route("/api/stops", methods=["GET"])
    def list_stops():
        stops = fetch_all_stops(app.config["DB_PATH"])
        return jsonify({"stops": stops, "count": len(stops), "is_simulated": True})

    @app.route("/api/buses", methods=["GET"])
    def list_buses():
        query = request.args.get("q", "").strip()
        crowd_level = request.args.get("crowd_level", "").strip()
        sort_by = request.args.get("sort", "departure").strip()

        all_buses = _get_enriched_buses(app.config["DB_PATH"])
        summary = compute_fleet_summary(all_buses)

        if crowd_level and crowd_level.lower() != "all":
            if crowd_level.lower() not in VALID_CROWD_LEVELS:
                return (
                    jsonify(
                        {
                            "error": "Invalid crowd_level filter. Use Low, Medium, High, Full, or All."
                        }
                    ),
                    400,
                )

        filtered = _filter_and_sort_buses(
            all_buses, query=query, crowd_level=crowd_level, sort_by=sort_by
        )
        return jsonify(
            {
                "buses": filtered,
                "count": len(filtered),
                "total_count": len(all_buses),
                "summary": summary,
                "is_simulated": True,
            }
        )

    @app.route("/api/buses/<int:bus_id>", methods=["GET"])
    def get_bus(bus_id: int):
        raw = fetch_bus_raw_by_id(bus_id, app.config["DB_PATH"])
        if raw is None:
            return jsonify({"error": f"Bus with ID {bus_id} not found."}), 404
        return jsonify({"bus": enrich_bus(raw), "is_simulated": True})

    @app.route("/api/buses/<int:bus_id>/occupancy", methods=["PUT"])
    def update_occupancy(bus_id: int):
        payload = request.get_json(silent=True)
        if not isinstance(payload, dict) or "passenger_count" not in payload:
            return (
                jsonify({"error": "JSON body with integer field 'passenger_count' is required."}),
                400,
            )

        raw_value = payload["passenger_count"]
        if isinstance(raw_value, bool):
            return jsonify({"error": "'passenger_count' must be a whole number."}), 400
        try:
            passenger_count = int(raw_value)
            if float(raw_value) != passenger_count:
                raise ValueError("Not an integer")
        except (TypeError, ValueError):
            return jsonify({"error": "'passenger_count' must be a whole number."}), 400

        try:
            updated_raw = update_bus_passenger_count(
                bus_id, passenger_count, app.config["DB_PATH"]
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400

        if updated_raw is None:
            return jsonify({"error": f"Bus with ID {bus_id} not found."}), 404

        all_buses = _get_enriched_buses(app.config["DB_PATH"])
        return jsonify(
            {
                "message": f"Updated simulated passenger count for Bus {updated_raw['bus_number']}.",
                "bus": enrich_bus(updated_raw),
                "summary": compute_fleet_summary(all_buses),
                "is_simulated": True,
            }
        )

    @app.route("/api/search", methods=["GET", "POST"])
    def search_routes():
        if request.method == "POST":
            payload = request.get_json(silent=True) or {}
            source = str(payload.get("source", "")).strip()
            destination = str(payload.get("destination", "")).strip()
        else:
            source = request.args.get("source", "").strip()
            destination = request.args.get("destination", "").strip()

        # Input validation
        if not source and not destination:
            return (
                jsonify({"error": "Please enter both a starting point and a destination."}),
                400,
            )
        if not source:
            return jsonify({"error": "Please enter a starting point."}), 400
        if not destination:
            return jsonify({"error": "Please enter a destination."}), 400
        if source.lower() == destination.lower():
            return (
                jsonify(
                    {
                        "error": "Starting point and destination cannot be the same stop. Please choose two different Coimbatore stops."
                    }
                ),
                400,
            )

        stops = fetch_all_stops(app.config["DB_PATH"])
        stop_lookup = {s["name"].lower(): s["name"] for s in stops}

        invalid_stops: list[str] = []
        if source.lower() not in stop_lookup:
            invalid_stops.append(f"'{source}'")
        if destination.lower() not in stop_lookup:
            invalid_stops.append(f"'{destination}'")

        if invalid_stops:
            return (
                jsonify(
                    {
                        "error": (
                            f"Unknown stop(s): {', '.join(invalid_stops)}. "
                            f"Please select valid Coimbatore stops from the suggestions."
                        ),
                        "available_stops": [s["name"] for s in stops],
                    }
                ),
                400,
            )

        all_buses = _get_enriched_buses(app.config["DB_PATH"])
        result = recommend_routes(all_buses, stop_lookup[source.lower()], stop_lookup[destination.lower()])
        return jsonify(result)

    @app.route("/api/simulate", methods=["POST"])
    def simulate():
        raw_buses = simulate_crowd_shift(app.config["DB_PATH"])
        enriched = [enrich_bus(b) for b in raw_buses]
        return jsonify(
            {
                "message": "Simulated passenger counts updated across all Coimbatore buses.",
                "buses": enriched,
                "summary": compute_fleet_summary(enriched),
                "is_simulated": True,
            }
        )

    @app.route("/api/reset", methods=["POST"])
    def reset():
        reset_db(app.config["DB_PATH"])
        enriched = _get_enriched_buses(app.config["DB_PATH"])
        return jsonify(
            {
                "message": "Database reset to default simulated Coimbatore sample dataset.",
                "buses": enriched,
                "summary": compute_fleet_summary(enriched),
                "is_simulated": True,
            }
        )

    @app.errorhandler(404)
    def not_found(_err):
        if request.path.startswith("/api/"):
            return jsonify({"error": "API endpoint not found."}), 404
        return render_template("index.html", stops=fetch_all_stops(app.config["DB_PATH"])), 404

    @app.errorhandler(405)
    def method_not_allowed(_err):
        return jsonify({"error": "HTTP method not allowed for this endpoint."}), 405

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
