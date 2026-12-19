"""Unit tests with invented ids only."""
import unittest

from pbpaudit import (align_pitches, charged_strikeouts, check_sequence, coverage_gaps,
                      normalize_retrosheet, normalize_statcast, not_final_as_of, pitch_counts,
                      resumed_games)


class Coverage(unittest.TestCase):
    def test_all_extra_inning_games_dropped(self):
        r = coverage_gaps(["G1", "G2", "G3", "G4"], ["G1", "G2"], {"extra": {"G3", "G4"}})
        self.assertEqual(r["missing"], ["G3", "G4"])
        self.assertIn("feature_extra", r["flags"])
        self.assertEqual(r["by_feature"]["extra"]["share_of_missing"], 1.0)

    def test_scattered_gap_not_tied_to_feature(self):
        r = coverage_gaps(["G1", "G2", "G3", "G4"], ["G1", "G3"], {"extra": {"G3", "G4"}})
        self.assertEqual(r["flags"], ["missing"])

    def test_complete_and_unexpected(self):
        self.assertEqual(coverage_gaps(["G1"], ["G1"])["flags"], [])
        self.assertEqual(coverage_gaps([], ["G9"])["flags"], ["unexpected"])


class PitchCounts(unittest.TestCase):
    def test_counts_and_modifiers(self):
        rows = pitch_counts("C*B>F1BX")
        self.assertEqual([r[:3] for r in rows],
                         [("C", 0, 0), ("B", 0, 1), ("F", 1, 1), ("B", 1, 2), ("X", 2, 2)])

    def test_foul_with_two_strikes_does_not_add(self):
        self.assertEqual(pitch_counts("CSFFS")[-1][:3], ("S", 0, 2))

    def test_automatic_codes_count_but_are_not_thrown(self):
        rows = pitch_counts("ABV")
        self.assertEqual([(r[1], r[2], r[3]) for r in rows], [(0, 0, False), (0, 1, True), (1, 1, False)])

    def test_unknown(self):
        self.assertIsNone(pitch_counts("BUB"))
        self.assertIsNone(pitch_counts("BZ"))
        self.assertEqual(pitch_counts(""), [])


class CheckSequence(unittest.TestCase):
    def test_clean_records(self):
        self.assertEqual(check_sequence("CBFS", "12", "K"), [])
        self.assertEqual(check_sequence("BBVB", "30", "W"), [])
        self.assertEqual(check_sequence("B1", "10", "PO1(13)"), [])     # pickoff after a ball
        self.assertEqual(check_sequence("B>C", "10", "CS2(26)"), [])    # steal on a pitch
        self.assertEqual(check_sequence("CSS+3", "02", "K"), [])        # catcher throw after K
        self.assertEqual(check_sequence("", "??", "W"), [])             # no sequence recorded

    def test_swapped_automatic_codes_are_caught(self):
        # A walk whose fourth ball is an automatic ball, read with A and V swapped.
        self.assertIn("walk_without_four_balls", check_sequence("BBBA", "30", "W"))

    def test_after_terminal_and_unknown(self):
        self.assertIn("after_terminal", check_sequence("BBBBB", None, None))
        self.assertEqual(check_sequence("BU", "10", "W"), ["unknown_pitch"])
        self.assertEqual(check_sequence("BZ", "10", "W"), ["unknown_code"])
        self.assertEqual(check_sequence("BUZ", "10", "W"), ["unknown_code"])

    def test_question_marks_skip_digits(self):
        self.assertEqual(check_sequence("CBFS", "?2", "K"), [])
        self.assertIn("strikeout_without_three_strikes", check_sequence("CB", "11", "K"))


class Alignment(unittest.TestCase):
    def test_hidden_misalignment(self):
        a = normalize_retrosheet("BCX")
        b = normalize_statcast(["called_strike", "ball", "hit_into_play"])
        r = align_pitches(a, b)
        self.assertTrue(r["final_equal"])
        self.assertEqual(r["first_divergence"], 1)   # both start 0-0
        self.assertEqual(r["flags"], ["hidden_misalignment"])

    def test_identical_and_length(self):
        a = normalize_retrosheet("BFX")
        self.assertEqual(align_pitches(a, ["ball", "foul", "in_play"])["flags"], [])
        self.assertIn("length_mismatch", align_pitches(a, ["ball", "in_play"])["flags"])

    def test_normalizers(self):
        self.assertEqual(normalize_retrosheet("V*A"), ["auto_ball", "auto_strike"])
        self.assertIsNone(normalize_statcast(["ball", "mystery"]))
        self.assertIsNone(normalize_retrosheet("BU"))
        self.assertEqual(normalize_statcast([]), [])


def _schedule():
    return {"dates": [{"games": [
        {"gamePk": 9001, "officialDate": "2025-05-03", "gameDate": "2025-05-03T23:10:00Z",
         "resumeGameDate": "2025-05-05"},
        {"gamePk": 9001, "officialDate": "2025-05-03", "gameDate": "2025-05-05T18:10:00Z",
         "resumedFromDate": "2025-05-03"},
        {"gamePk": 9002, "officialDate": "2025-05-03", "gameDate": "2025-05-03T23:10:00Z"}]}]}


class Suspended(unittest.TestCase):
    def test_resumed(self):
        (r,) = resumed_games(_schedule())
        self.assertEqual((r["gamePk"], r["completedDate"], r["days_late"]), (9001, "2025-05-05", 2))
        self.assertTrue(r["crosses_week"])          # Saturday to Monday
        self.assertFalse(r["crosses_month"])

    def test_not_final_as_of(self):
        self.assertEqual(not_final_as_of(_schedule(), "2025-05-04"), [9001])
        self.assertEqual(not_final_as_of(_schedule(), "2025-05-05"), [])
        self.assertEqual(not_final_as_of(_schedule(), "2025-05-02"), [])

    def test_resumed_entry_only_and_empty(self):
        only = [_schedule()["dates"][0]["games"][1]]
        self.assertEqual(resumed_games(only)[0]["completedDate"], "2025-05-05")
        self.assertEqual(resumed_games({}), [])


def _pbp(sub_strikes, event="strikeout"):
    return {"allPlays": [{"about": {"atBatIndex": 7}, "result": {"eventType": event},
                          "matchup": {"batter": {"id": 9102}},
                          "playEvents": [
                              {"isPitch": True, "count": {"balls": 0, "strikes": 1}},
                              {"isPitch": True, "count": {"balls": 0, "strikes": sub_strikes}},
                              {"details": {"eventType": "offensive_substitution"},
                               "player": {"id": 9102}, "replacedPlayer": {"id": 9101}},
                              {"isPitch": True, "count": {"balls": 0, "strikes": 3}}]}]}


class CrossCheckFixes(unittest.TestCase):
    """Cases raised by the independent black-box review."""

    def test_count_compared_at_terminal_pitch(self):
        flags = check_sequence("CSSB", "02", "K")
        self.assertIn("after_terminal", flags)
        self.assertNotIn("count_mismatch", flags)

    def test_pinch_runner_is_not_a_pinch_hitter(self):
        pbp = _pbp(2)
        pbp["allPlays"][0]["playEvents"][2]["player"] = {"id": 9201}   # runner, not the batter
        self.assertEqual(charged_strikeouts(pbp), [])

    def test_unknown_class_raises(self):
        with self.assertRaises(ValueError):
            align_pitches(["ball", None], ["ball", "ball"])


class ReviewFixes(unittest.TestCase):
    """Cases raised by the independent pre-release review."""

    def test_substitution_record_uses_count_after_pitches(self):
        self.assertEqual(check_sequence("CBBBS", "32", "NP"), [])
        self.assertEqual(check_sequence("CBBBS", "31", "NP"), [])     # older convention
        self.assertIn("count_mismatch", check_sequence("CBBBS", "02", "NP"))

    def test_event_suffixes_and_bad_count(self):
        self.assertIn("walk_without_four_balls", check_sequence("BBB", "20", "W!"))
        self.assertEqual(check_sequence("CBFS", 12, "K"), [])

    def test_two_pinch_hitters_charge_the_first_two_strike_batter(self):
        pbp = {"allPlays": [{"about": {"atBatIndex": 3}, "result": {"eventType": "strikeout"},
                             "matchup": {"batter": {"id": 9303}},
                             "playEvents": [
                                 {"isPitch": True, "count": {"balls": 0, "strikes": 2}},
                                 {"details": {"eventType": "offensive_substitution"},
                                  "player": {"id": 9302}, "replacedPlayer": {"id": 9301}},
                                 {"details": {"eventType": "offensive_substitution"},
                                  "player": {"id": 9303}, "replacedPlayer": {"id": 9302}},
                                 {"isPitch": True, "count": {"balls": 0, "strikes": 3}}]}]}
        self.assertEqual(charged_strikeouts(pbp)[0]["charged"], 9301)

    def test_completed_early_is_not_a_resumed_game(self):
        sched = _schedule()
        for g in sched["dates"][0]["games"][:2]:
            g["status"] = {"detailedState": "Completed Early"}
        self.assertEqual(resumed_games(sched), [])

    def test_malformed_inputs(self):
        self.assertEqual(charged_strikeouts({"allPlays": [{"result": None}]}), [])
        self.assertEqual(charged_strikeouts([]), [])
        self.assertEqual(resumed_games([{"gamePk": 1, "officialDate": "TBD", "resumeGameDate": "TBD"}]), [])
        self.assertEqual(normalize_statcast(["swinging_pitchout"]), ["strike"])


class ChargedStrikeouts(unittest.TestCase):
    def test_two_strike_pinch_hitter(self):
        self.assertEqual(charged_strikeouts(_pbp(2)),
                         [{"atBatIndex": 7, "batter": 9102, "charged": 9101, "flag": "charged_differs"}])

    def test_one_strike_or_not_strikeout(self):
        self.assertEqual(charged_strikeouts(_pbp(1)), [])
        self.assertEqual(charged_strikeouts(_pbp(2, "field_out")), [])
        self.assertEqual(charged_strikeouts({}), [])


if __name__ == "__main__":
    unittest.main()
