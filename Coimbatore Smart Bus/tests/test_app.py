"""Automated unit and API integration tests for Coimbatore Smart Bus system."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from recommender import calculate_occupancy, classify_crowd


class TestCrowdClassification(unittest.TestCase):
    def test_calculate_occupancy(self):
        self.assertEqual(calculate_occupancy(0, 60), 0.0)
        self.assertEqual(calculate_occupancy(18, 60), 30.0)
        self.assertEqual(calculate_occupancy(30, 60), 50.0)
        self.assertEqual(calculate_occupancy(60, 60), 100.0)
        self.assertEqual(calculate_occupancy(10, 0), 0.0)

    def test_classify_thresholds(self):
        self.assertEqual(classify_crowd(0.0)["level"], "Low")
        self.assertEqual(classify_crowd(30.0)["level"], "Low")
        self.assertEqual(classify_crowd(30.1)["level"], "Medium")
        self.assertEqual(classify_crowd(60.0)["level"], "Medium")
        self.assertEqual(classify_crowd(60.1)["level"], "High")
        self.assertEqual(classify_crowd(85.0)["level"], "High")
        self.assertEqual(classify_crowd(85.1)["level"], "Full")
        self.assertEqual(classify_crowd(100.0)["level"], "Full")


class TestSmartBusAPI(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp_dir.name, "test_bus.db")
        self.app = create_app(db_path=self.db_path)
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def test_home_page_loads(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        html = resp.get_data(as_text=True)
        self.assertIn("Coimbatore Smart Bus", html)
        self.assertIn("Simulated Data", html)

    def test_health_and_stops(self):
        health = self.client.get("/api/health").get_json()
        self.assertEqual(health["status"], "ok")
        self.assertTrue(health["simulated_data"])

        stops = self.client.get("/api/stops").get_json()
        self.assertGreaterEqual(stops["count"], 15)
        names = [s["name"] for s in stops["stops"]]
        self.assertIn("Gandhipuram", names)
        self.assertIn("SITRA Airport", names)

    def test_list_buses_filter_and_sort(self):
        data = self.client.get("/api/buses").get_json()
        self.assertGreaterEqual(data["total_count"], 20)
        self.assertEqual(data["summary"]["total_buses"], data["total_count"])
        self.assertTrue(data["is_simulated"])

        full_only = self.client.get("/api/buses?crowd_level=Full").get_json()
        self.assertGreater(full_only["count"], 0)
        for bus in full_only["buses"]:
            self.assertEqual(bus["crowd_level"], "Full")

        invalid_filter = self.client.get("/api/buses?crowd_level=Extreme")
        self.assertEqual(invalid_filter.status_code, 400)

        sorted_asc = self.client.get("/api/buses?sort=occupancy_asc").get_json()["buses"]
        occs = [b["occupancy_pct"] for b in sorted_asc]
        self.assertEqual(occs, sorted(occs))

    def test_search_validation(self):
        self.assertEqual(self.client.post("/api/search", json={}).status_code, 400)
        self.assertEqual(
            self.client.post("/api/search", json={"source": "Gandhipuram", "destination": ""}).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(
                "/api/search", json={"source": "Gandhipuram", "destination": "Gandhipuram"}
            ).status_code,
            400,
        )
        resp = self.client.post(
            "/api/search", json={"source": "Gandhipuram", "destination": "Mars"}
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("Unknown stop", resp.get_json()["error"])

    def test_normal_direct_recommendation_least_crowded(self):
        resp = self.client.post(
            "/api/search",
            json={"source": "Gandhipuram", "destination": "Marudhamalai"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "direct_recommended")
        self.assertFalse(data["alternative_triggered"])
        self.assertEqual(data["recommended"]["bus_number"], "70B")
        self.assertEqual(data["recommended"]["crowd_level"], "Low")

    def test_next_two_full_triggers_later_direct_and_transfer(self):
        resp = self.client.post(
            "/api/search",
            json={"source": "Gandhipuram", "destination": "SITRA Airport"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["next_two_direct_full"])
        self.assertTrue(data["alternative_triggered"])
        self.assertEqual(data["status"], "alternative_recommended")
        self.assertEqual(data["recommended"]["bus_number"], "96A")
        self.assertEqual(data["recommended"]["option_type"], "later_direct")
        alt_types = {a["option_type"] for a in data["alternative_routes"]}
        self.assertIn("transfer", alt_types)

    def test_next_two_full_triggers_transfer_when_no_later_direct(self):
        resp = self.client.post(
            "/api/search",
            json={"source": "Gandhipuram", "destination": "Thudiyalur"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["next_two_direct_full"])
        self.assertEqual(data["status"], "alternative_recommended")
        self.assertEqual(data["recommended"]["option_type"], "transfer")
        self.assertEqual(len(data["recommended"]["legs"]), 2)

    def test_no_suitable_alternative_message(self):
        resp = self.client.post(
            "/api/search",
            json={"source": "Pollachi", "destination": "Valparai"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertEqual(data["status"], "no_suitable_alternative")
        self.assertIsNone(data["recommended"])
        self.assertIn("No suitable alternative", data["message"])

    def test_update_occupancy_changes_recommendation_and_validates(self):
        buses = self.client.get("/api/buses").get_json()["buses"]
        bus_14a = next(b for b in buses if b["bus_number"] == "14A")

        # Validation failures
        self.assertEqual(
            self.client.put(f"/api/buses/{bus_14a['id']}/occupancy", json={"passenger_count": -1}).status_code,
            400,
        )
        self.assertEqual(
            self.client.put(
                f"/api/buses/{bus_14a['id']}/occupancy",
                json={"passenger_count": bus_14a["capacity"] + 5},
            ).status_code,
            400,
        )
        self.assertEqual(
            self.client.put(f"/api/buses/{bus_14a['id']}/occupancy", json={"passenger_count": "abc"}).status_code,
            400,
        )

        # Lower 14A to 10/60 (16.7% Low) -> alternative trigger should turn OFF!
        upd = self.client.put(
            f"/api/buses/{bus_14a['id']}/occupancy",
            json={"passenger_count": 10},
        )
        self.assertEqual(upd.status_code, 200)
        self.assertEqual(upd.get_json()["bus"]["crowd_level"], "Low")

        search = self.client.post(
            "/api/search",
            json={"source": "Gandhipuram", "destination": "SITRA Airport"},
        ).get_json()
        self.assertEqual(search["status"], "direct_recommended")
        self.assertFalse(search["alternative_triggered"])
        self.assertEqual(search["recommended"]["bus_number"], "14A")

    def test_simulate_and_reset(self):
        sim = self.client.post("/api/simulate")
        self.assertEqual(sim.status_code, 200)
        self.assertTrue(sim.get_json()["is_simulated"])

        reset = self.client.post("/api/reset")
        self.assertEqual(reset.status_code, 200)
        buses = reset.get_json()["buses"]
        bus_14a = next(b for b in buses if b["bus_number"] == "14A")
        self.assertEqual(bus_14a["passenger_count"], 56)


if __name__ == "__main__":
    unittest.main()
