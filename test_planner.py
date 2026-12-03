"""Tests for the Field Visit Planner. Run with: python -m unittest -v"""
import json
import os
import tempfile
import unittest

import cli
import planner

HERE = os.path.dirname(os.path.abspath(__file__))


def visit(id, staff="Ali", city="Ipoh", start="2026-12-08 09:00",
          end="2026-12-08 10:00", client="Client"):
    return {"id": id, "staff": staff, "client": client, "city": city,
            "start": start, "end": end}


def kinds(flags, key):
    """Just the flag type (OVERLAP / TRAVEL / INVALID) for a visit."""
    return sorted({m.split(":")[0].split(" ")[0] for m in flags.get(key, [])})


class SampleDataTests(unittest.TestCase):
    """The expected results for the data given in the assessment."""

    def setUp(self):
        self.visits = planner.load_visits(os.path.join(HERE, "visits.json"))
        self.flags = planner.analyse(self.visits)

    def test_ali_overlap(self):
        self.assertEqual(kinds(self.flags, 1), ["OVERLAP"])
        self.assertEqual(kinds(self.flags, 2), ["OVERLAP"])

    def test_ali_travel_to_kampar(self):
        self.assertEqual(kinds(self.flags, 3), ["TRAVEL"])
        self.assertIn("only 30 min", self.flags[3][0])

    def test_back_to_back_same_city_is_fine(self):
        # Visit 4 ends at 10:00 and visit 5 starts at 10:00: not an overlap.
        self.assertNotIn(4, self.flags)
        self.assertNotIn(5, self.flags)
        self.assertNotIn(6, self.flags)  # 3 hours to reach Shah Alam

    def test_ravi_end_before_start_is_invalid(self):
        self.assertEqual(kinds(self.flags, 7), ["INVALID"])
        self.assertNotIn(8, self.flags)

    def test_exactly_four_flagged(self):
        self.assertEqual(sorted(self.flags), [1, 2, 3, 7])

    def test_schedule_sorted_by_start(self):
        groups = planner.schedules_by_staff(self.visits)
        self.assertEqual(list(groups), ["Ali", "Mei Ling", "Ravi"])
        self.assertEqual([v["id"] for v in groups["Ali"]], [1, 2, 3])

    def test_daily_summary(self):
        statuses = {"1": "Done", "3": "Late"}
        summary = planner.daily_summary(self.visits, statuses, self.flags)
        self.assertEqual(summary["2026-12-08"],
                         {"total": 6, "done": 1, "late": 1, "flagged": 3})
        self.assertEqual(summary["2026-12-09"],
                         {"total": 2, "done": 0, "late": 0, "flagged": 1})


class ValidationTests(unittest.TestCase):

    def test_bad_date_format(self):
        flags = planner.analyse([visit(1, start="08/12/2026 9am")])
        self.assertEqual(kinds(flags, 1), ["INVALID"])

    def test_impossible_date(self):
        flags = planner.analyse([visit(1, start="2026-02-30 09:00")])
        self.assertEqual(kinds(flags, 1), ["INVALID"])

    def test_missing_and_empty_fields(self):
        v = visit(1, staff="  ")
        del v["city"]
        messages = planner.analyse([v])[1]
        self.assertTrue(any("staff" in m for m in messages))
        self.assertTrue(any("city" in m for m in messages))

    def test_zero_length_visit(self):
        flags = planner.analyse([visit(1, end="2026-12-08 09:00")])
        self.assertEqual(kinds(flags, 1), ["INVALID"])

    def test_duplicate_id(self):
        flags = planner.analyse([visit(1), visit(1, staff="Ravi")])
        self.assertTrue(any("Duplicate id" in m for m in flags[1]))

    def test_missing_id_uses_row_number(self):
        v = visit(1)
        v["id"] = "abc"
        flags = planner.analyse([v])
        self.assertIn("row1", flags)

    def test_invalid_record_not_used_for_overlap(self):
        bad = visit(1, end="2026-12-08 08:00")          # end before start
        good = visit(2, start="2026-12-08 07:30")
        flags = planner.analyse([bad, good])
        self.assertNotIn(2, flags)


class OverlapAndTravelTests(unittest.TestCase):

    def test_long_visit_overlaps_two_later_visits(self):
        visits = [visit(1, end="2026-12-08 12:00"),
                  visit(2, start="2026-12-08 10:00", end="2026-12-08 10:30"),
                  visit(3, start="2026-12-08 11:00", end="2026-12-08 11:30")]
        flags = planner.analyse(visits)
        self.assertEqual(len(flags[1]), 2)
        self.assertEqual(kinds(flags, 3), ["OVERLAP"])

    def test_different_staff_never_overlap(self):
        flags = planner.analyse([visit(1), visit(2, staff="Ravi")])
        self.assertEqual(flags, {})

    def test_exactly_60_minutes_is_ok(self):
        visits = [visit(1), visit(2, city="Kampar", start="2026-12-08 11:00",
                                   end="2026-12-08 12:00")]
        self.assertEqual(planner.analyse(visits), {})

    def test_59_minutes_is_flagged(self):
        visits = [visit(1), visit(2, city="Kampar", start="2026-12-08 10:59",
                                   end="2026-12-08 12:00")]
        self.assertEqual(kinds(planner.analyse(visits), 2), ["TRAVEL"])

    def test_city_compare_ignores_case_and_spaces(self):
        visits = [visit(1), visit(2, city=" ipoh ", start="2026-12-08 10:00",
                                   end="2026-12-08 11:00")]
        self.assertEqual(planner.analyse(visits), {})

    def test_input_order_does_not_matter(self):
        visits = [visit(2, city="Kampar", start="2026-12-08 10:30",
                        end="2026-12-08 11:00"), visit(1)]
        self.assertEqual(kinds(planner.analyse(visits), 2), ["TRAVEL"])


class StatusTests(unittest.TestCase):

    def setUp(self):
        self.visits = [visit(1)]

    def test_set_status_is_case_insensitive(self):
        self.assertEqual(planner.set_status({}, self.visits, 1, "done"), {"1": "Done"})

    def test_rejects_unknown_status(self):
        with self.assertRaises(ValueError):
            planner.set_status({}, self.visits, 1, "Finished")

    def test_rejects_unknown_id(self):
        with self.assertRaises(ValueError):
            planner.set_status({}, self.visits, 99, "Done")

    def test_mark_is_saved_between_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            status_file = os.path.join(tmp, "status.json")
            cli.main(["--status", status_file, "mark", "1", "late"])
            with open(status_file) as f:
                self.assertEqual(json.load(f), {"1": "Late"})


if __name__ == "__main__":
    unittest.main()
