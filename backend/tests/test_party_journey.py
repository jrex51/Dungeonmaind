"""Issue #79: ordered, source-confirmed stops survive repeated routes and reloads."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pydantic import ValidationError
from test_map_generator import event, generate
from app.base_models.map_models import MapData
from app.functions.geographic_mapping.map_store import MapStore


def trip(id, time, source="Waterdeep", target="Neverwinter", text=None):
    return event(id, "travel", time, time + 5, [source, target],
                 text or f"We travelled from {source} to {target}.")


class PartyJourneyTests(unittest.TestCase):
    def test_repeated_routes_keep_individual_times_evidence_and_sources(self):
        graph = generate([trip("last", 30), trip("first", 2),
                          trip("return", 20, "Neverwinter", "Waterdeep")], [])
        self.assertEqual([move.timestamp for move in graph.journey], [2, 20, 30])
        self.assertEqual([move.source_event_ids for move in graph.journey],
                         [["first"], ["return"], ["last"]])
        self.assertEqual(graph.journey[0].edge_id, graph.journey[2].edge_id)
        self.assertNotEqual(graph.journey[0].id, graph.journey[2].id)
        self.assertEqual(len(graph.edges), 2)
        self.assertTrue(all(move.evidence for move in graph.journey))

    def test_route_and_its_arrival_are_one_stop_in_the_same_event(self):
        # The real audio grouped each route and its arrival into one event.
        for arrival in ("We arrived in Neverwinter.", "We reached Neverwinter.",
                        "We entered Neverwinter."):
            with self.subTest(arrival=arrival):
                graph = generate([trip("a", 2, text=(
                    "We travelled from Waterdeep to Neverwinter. " + arrival))], [])
                move, = graph.journey
                self.assertEqual((move.source, move.target), ("waterdeep", "neverwinter"))
                self.assertIn(arrival, move.evidence)
                self.assertEqual(graph.edges[0].count, 1)

    def test_long_audio_five_routes_do_not_become_ten_stops(self):
        legs = [
            ("village", "forest", 2, "We arrived at the forest in the morning."),
            ("forest", "bridge", 28, "We reached the bridge at noon."),
            ("bridge", "castle", 42, "We entered the castle through the front gate."),
            ("castle", "tavern", 70, "We entered the tavern in the afternoon."),
            ("tavern", "temple", 84, "We arrived at the temple before sunset."),
        ]
        graph = generate([
            trip(str(index), time, source, target,
                 f"The party travelled from the {source} to the {target}. {arrival}")
            for index, (source, target, time, arrival) in enumerate(legs)
        ], [])
        self.assertEqual(len(graph.journey), 5)
        self.assertEqual([move.timestamp for move in graph.journey], [2, 28, 42, 70, 84])
        self.assertTrue(all(move.source is not None for move in graph.journey))

    def test_same_place_arrivals_in_different_events_are_preserved(self):
        graph = generate([
            trip("trip", 2),
            event("arrival", "travel", 20, 25, ["Neverwinter"], "We arrived in Neverwinter."),
        ], [])
        self.assertEqual(len(graph.journey), 2)
        self.assertEqual([move.timestamp for move in graph.journey], [2, 20])
        self.assertIsNone(graph.journey[1].source)

    def test_different_standalone_arrival_in_same_event_is_preserved(self):
        graph = generate([event("a", "travel", 2, 20,
            ["Waterdeep", "Neverwinter", "Luskan"],
            "We travelled from Waterdeep to Neverwinter. We arrived in Luskan.")], [])
        self.assertEqual([move.target for move in graph.journey], ["neverwinter", "luskan"])
        self.assertIsNone(graph.journey[1].source)

    def test_separate_arrivals_show_stops_without_inventing_a_route(self):
        graph = generate([
            event("a", "travel", 1, 5, ["Waterdeep"], "We arrived in Waterdeep."),
            event("b", "travel", 10, 15, ["Neverwinter"], "We arrived in Neverwinter."),
        ], [])
        self.assertEqual([move.target for move in graph.journey], ["waterdeep", "neverwinter"])
        self.assertTrue(all(move.source is None and move.edge_id is None for move in graph.journey))
        self.assertEqual(graph.edges, [])

    def test_split_departure_arrival_preserves_both_quotes_and_confirmation_time(self):
        graph = generate([
            event("leave", "travel", 1, 5, ["Waterdeep"], "We left Waterdeep."),
            event("arrive", "travel", 10, 15, ["Neverwinter"], "We arrived in Neverwinter."),
        ], [])
        move, = graph.journey
        self.assertEqual((move.source, move.target, move.timestamp), ("waterdeep", "neverwinter", 10))
        self.assertEqual(move.source_event_ids, ["arrive", "leave"])
        self.assertIn("We left Waterdeep.", move.evidence)
        self.assertIn("We arrived in Neverwinter.", move.evidence)

    def test_plans_cancelled_trips_flashbacks_and_npcs_never_enter_journey(self):
        for text in [
            "We plan to travel from Waterdeep to Neverwinter.",
            "We cancelled our journey from Waterdeep to Neverwinter.",
            "In a flashback, we travelled from Waterdeep to Neverwinter.",
            "The merchant travelled from Waterdeep to Neverwinter.",
            "We will arrive in Neverwinter tomorrow.",
        ]:
            with self.subTest(text=text):
                self.assertEqual(generate([trip("bad", 1, text=text)], []).journey, [])

    def test_disconnected_trips_stay_disconnected_in_order(self):
        graph = generate([trip("a", 1), trip("b", 20, "Luskan", "Silverymoon")], [])
        self.assertEqual([(m.source, m.target) for m in graph.journey],
                         [("waterdeep", "neverwinter"), ("luskan", "silverymoon")])
        self.assertEqual(len(graph.edges), 2)

    def test_individual_history_roundtrips_through_map_store(self):
        graph = generate([trip("a", 1), trip("b", 20)], [])
        with TemporaryDirectory() as directory:
            path = Path(directory) / "map.json"
            MapStore(path).replace_map(graph)
            self.assertEqual(MapStore(path).get_map(), graph)

    def test_legacy_and_new_empty_maps_are_distinguishable(self):
        self.assertIsNone(MapData.model_validate({"nodes": [], "edges": []}).journey)
        self.assertEqual(generate([], []).journey, [])

    def test_invalid_references_duplicates_and_times_are_rejected(self):
        graph = generate([trip("a", 1)], [])
        for field, value in [("edge_id", "missing"), ("target", "missing"),
                             ("timestamp", -1), ("timestamp", float("nan"))]:
            data = graph.model_dump()
            data["journey"][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValidationError):
                MapData.model_validate(data)
        data = graph.model_dump()
        data["journey"].append(data["journey"][0].copy())
        with self.assertRaises(ValidationError):
            MapData.model_validate(data)


if __name__ == "__main__":
    unittest.main()
