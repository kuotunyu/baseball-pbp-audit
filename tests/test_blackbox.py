"""Black-box tests, written independently from the written specification without seeing
the implementation. Cases the first draft of the specification left open were settled in
the specification and are asserted here. All ids are invented.
"""

from __future__ import annotations

import unittest

from pbpaudit import (
    align_pitches,
    charged_strikeouts,
    check_sequence,
    coverage_gaps,
    normalize_retrosheet,
    normalize_statcast,
    not_final_as_of,
    pitch_counts,
    resumed_games,
)


class TestCoverageGaps(unittest.TestCase):
    def test_missing_and_feature_all_missing_triggers_flags(self) -> None:
        expected = ["TST202501030", "TST202501010", "TST202501020"]
        parsed = ["TST202501010"]
        features = {"extra_innings": {"TST202501020", "TST202501030"}}

        res = coverage_gaps(expected, parsed, features=features)

        self.assertEqual(res["missing"], ["TST202501020", "TST202501030"])
        self.assertEqual(res["unexpected"], [])
        self.assertEqual(res["by_feature"]["extra_innings"]["n"], 2)
        self.assertEqual(res["by_feature"]["extra_innings"]["missing"], 2)
        self.assertAlmostEqual(res["by_feature"]["extra_innings"]["share_of_missing"], 1.0)
        self.assertIn("missing", res["flags"])
        self.assertIn("feature_extra_innings", res["flags"])
        self.assertNotIn("unexpected", res["flags"])

    def test_feature_all_missing_with_other_missing_still_flags_feature(self) -> None:
        expected = ["TST202501010", "TST202501020", "TST202501030"]
        parsed = ["TST202501010"]
        features = {"extra_innings": {"TST202501020"}}

        res = coverage_gaps(expected, parsed, features=features)

        self.assertEqual(res["missing"], ["TST202501020", "TST202501030"])
        self.assertEqual(res["by_feature"]["extra_innings"]["n"], 1)
        self.assertEqual(res["by_feature"]["extra_innings"]["missing"], 1)
        self.assertAlmostEqual(res["by_feature"]["extra_innings"]["share_of_missing"], 0.5)
        self.assertIn("missing", res["flags"])
        self.assertIn("feature_extra_innings", res["flags"])

    def test_all_missing_share_same_feature_flags_feature(self) -> None:
        expected = ["TST202501010", "TST202501020", "TST202501030"]
        parsed = ["TST202501010", "TST202501020"]
        features = {"extra_innings": {"TST202501020", "TST202501030"}}

        res = coverage_gaps(expected, parsed, features=features)

        self.assertEqual(res["missing"], ["TST202501030"])
        self.assertEqual(res["by_feature"]["extra_innings"]["n"], 2)
        self.assertEqual(res["by_feature"]["extra_innings"]["missing"], 1)
        self.assertAlmostEqual(res["by_feature"]["extra_innings"]["share_of_missing"], 1.0)
        self.assertIn("missing", res["flags"])
        self.assertIn("feature_extra_innings", res["flags"])

    def test_unexpected_only_triggers_unexpected_flag(self) -> None:
        expected = ["TST202501010"]
        parsed = ["TST202501030", "TST202501010", "TST202501020"]

        res = coverage_gaps(expected, parsed)

        self.assertEqual(res["missing"], [])
        self.assertEqual(res["unexpected"], ["TST202501020", "TST202501030"])
        self.assertIn("unexpected", res["flags"])
        self.assertNotIn("missing", res["flags"])

    def test_complete_match_no_flags(self) -> None:
        expected = (g for g in ["TST202501020", "TST202501010"])
        parsed = (g for g in ["TST202501010", "TST202501020"])
        features = {"extra_innings": {"TST202501020"}}

        res = coverage_gaps(expected, parsed, features=features)

        self.assertEqual(res["missing"], [])
        self.assertEqual(res["unexpected"], [])
        self.assertEqual(res["by_feature"]["extra_innings"]["n"], 1)
        self.assertEqual(res["by_feature"]["extra_innings"]["missing"], 0)
        self.assertEqual(res["flags"], [])

    def test_partial_feature_missing_does_not_flag_feature(self) -> None:
        expected = ["TST202501010", "TST202501020", "TST202501030", "TST202501040"]
        parsed = ["TST202501010", "TST202501020"]
        features = {"extra_innings": {"TST202501010", "TST202501030"}}

        res = coverage_gaps(expected, parsed, features=features)

        self.assertEqual(res["missing"], ["TST202501030", "TST202501040"])
        self.assertEqual(res["by_feature"]["extra_innings"]["n"], 2)
        self.assertEqual(res["by_feature"]["extra_innings"]["missing"], 1)
        self.assertAlmostEqual(res["by_feature"]["extra_innings"]["share_of_missing"], 0.5)
        self.assertIn("missing", res["flags"])
        self.assertNotIn("feature_extra_innings", res["flags"])

    def test_empty_inputs(self) -> None:
        res = coverage_gaps([], [])

        self.assertEqual(res["missing"], [])
        self.assertEqual(res["unexpected"], [])
        self.assertEqual(res["by_feature"], {})
        self.assertEqual(res["flags"], [])

    def test_features_omitted_and_extra_feature_id_not_in_expected(self) -> None:
        res_no_feat = coverage_gaps(["TST202501010"], [])
        self.assertEqual(res_no_feat["missing"], ["TST202501010"])
        self.assertEqual(res_no_feat["unexpected"], [])
        self.assertEqual(res_no_feat["by_feature"], {})
        self.assertEqual(res_no_feat["flags"], ["missing"])

        res_extra_id = coverage_gaps(
            ["TST202501010", "TST202501020"],
            ["TST202501010"],
            features={"rain_delay": {"TST202501020", "TST202599990"}},
        )
        self.assertEqual(res_extra_id["by_feature"]["rain_delay"]["n"], 1)
        self.assertEqual(res_extra_id["by_feature"]["rain_delay"]["missing"], 1)
        self.assertAlmostEqual(res_extra_id["by_feature"]["rain_delay"]["share_of_missing"], 1.0)


class TestPitchCounts(unittest.TestCase):
    def test_ball_codes_B_I_P_V(self) -> None:
        self.assertEqual(
            pitch_counts("BIPV"),
            [
                ("B", 0, 0, True),
                ("I", 1, 0, True),
                ("P", 2, 0, True),
                ("V", 3, 0, False),
            ],
        )

    def test_strike_codes_C_S_M_Q_K_A(self) -> None:
        self.assertEqual(
            pitch_counts("CSA"),
            [
                ("C", 0, 0, True),
                ("S", 0, 1, True),
                ("A", 0, 2, False),
            ],
        )
        self.assertEqual(
            pitch_counts("MQK"),
            [
                ("M", 0, 0, True),
                ("Q", 0, 1, True),
                ("K", 0, 2, True),
            ],
        )
        self.assertEqual(
            pitch_counts("SCM"),
            [
                ("S", 0, 0, True),
                ("C", 0, 1, True),
                ("M", 0, 2, True),
            ],
        )
        self.assertEqual(
            pitch_counts("AKQ"),
            [
                ("A", 0, 0, False),
                ("K", 0, 1, True),
                ("Q", 0, 2, True),
            ],
        )

    def test_strike_codes_T_O_L_including_two_strikes(self) -> None:
        self.assertEqual(
            pitch_counts("TOT"),
            [
                ("T", 0, 0, True),
                ("O", 0, 1, True),
                ("T", 0, 2, True),
            ],
        )
        self.assertEqual(
            pitch_counts("CCO"),
            [
                ("C", 0, 0, True),
                ("C", 0, 1, True),
                ("O", 0, 2, True),
            ],
        )
        self.assertEqual(
            pitch_counts("CCL"),
            [
                ("C", 0, 0, True),
                ("C", 0, 1, True),
                ("L", 0, 2, True),
            ],
        )
        self.assertEqual(
            pitch_counts("LL"),
            [
                ("L", 0, 0, True),
                ("L", 0, 1, True),
            ],
        )

    def test_foul_codes_F_R_before_and_at_two_strikes(self) -> None:
        self.assertEqual(
            pitch_counts("FRFFRR"),
            [
                ("F", 0, 0, True),
                ("R", 0, 1, True),
                ("F", 0, 2, True),
                ("F", 0, 2, True),
                ("R", 0, 2, True),
                ("R", 0, 2, True),
            ],
        )

    def test_terminal_codes_H_X_Y(self) -> None:
        self.assertEqual(
            pitch_counts("BH"),
            [("B", 0, 0, True), ("H", 1, 0, True)],
        )
        self.assertEqual(
            pitch_counts("CX"),
            [("C", 0, 0, True), ("X", 0, 1, True)],
        )
        self.assertEqual(
            pitch_counts("BFY"),
            [("B", 0, 0, True), ("F", 1, 0, True), ("Y", 1, 1, True)],
        )

    def test_no_pitch_N_unchanged_and_not_actual(self) -> None:
        self.assertEqual(
            pitch_counts("BNCN"),
            [
                ("B", 0, 0, True),
                ("N", 1, 0, False),
                ("C", 1, 0, True),
                ("N", 1, 1, False),
            ],
        )

    def test_modifiers_and_non_alpha_skipped(self) -> None:
        self.assertEqual(
            pitch_counts("1+B*2.C3>(S)F /"),
            [
                ("B", 0, 0, True),
                ("C", 1, 0, True),
                ("S", 1, 1, True),
                ("F", 1, 2, True),
            ],
        )

    def test_unknown_code_U_and_unknown_letter_return_none(self) -> None:
        self.assertIsNone(pitch_counts("U"))
        self.assertIsNone(pitch_counts("BU"))
        self.assertIsNone(pitch_counts("Z"))
        self.assertIsNone(pitch_counts("BZ"))

    def test_empty_input(self) -> None:
        self.assertEqual(pitch_counts(""), [])

    def test_modifiers_only_missing_pitch_codes(self) -> None:
        self.assertEqual(pitch_counts("+*.123>()"), [])


class TestCheckSequence(unittest.TestCase):
    def test_unknown_code_flag(self) -> None:
        self.assertIn("unknown_pitch", check_sequence("BU"))  # 0.2.0: U is a known code for an unknown pitch
        self.assertIn("unknown_code", check_sequence("BZ"))

    def test_after_terminal_four_balls(self) -> None:
        self.assertIn("after_terminal", check_sequence("BBBBB"))

    def test_after_terminal_three_strikes(self) -> None:
        self.assertIn("after_terminal", check_sequence("CCCB"))
        self.assertIn("after_terminal", check_sequence("CCTB"))
        self.assertIn("after_terminal", check_sequence("CCOB"))
        self.assertIn("after_terminal", check_sequence("CCLB"))
        self.assertNotIn("after_terminal", check_sequence("CCFB"))

    def test_after_terminal_hbp_and_in_play(self) -> None:
        self.assertIn("after_terminal", check_sequence("HB"))
        self.assertIn("after_terminal", check_sequence("XB"))
        self.assertIn("after_terminal", check_sequence("YB"))

    def test_count_mismatch_and_match_ending_with_pitch(self) -> None:
        self.assertEqual(check_sequence("BCFX", count="12"), [])
        self.assertIn("count_mismatch", check_sequence("BCFX", count="13"))
        self.assertEqual(check_sequence("BBCS", count="21"), [])
        self.assertIn("count_mismatch", check_sequence("BBCS", count="22"))

    def test_count_v02_terminal_with_catcher_pickoff_CSS_plus_3(self) -> None:
        flags_ok = check_sequence("CSS+3", count="02")
        self.assertNotIn("count_mismatch", flags_ok)
        self.assertNotIn("after_terminal", flags_ok)
        self.assertIn("count_mismatch", check_sequence("CSS+3", count="03"))

    def test_count_v02_ending_with_pickoff_marker_B1(self) -> None:
        self.assertNotIn("count_mismatch", check_sequence("B1", count="10"))
        self.assertIn("count_mismatch", check_sequence("B1", count="00"))

    def test_count_wildcard_question_mark(self) -> None:
        self.assertNotIn("count_mismatch", check_sequence("BBCS", count="2?"))
        self.assertNotIn("count_mismatch", check_sequence("BBCS", count="?1"))
        self.assertNotIn("count_mismatch", check_sequence("BBCS", count="??"))
        self.assertIn("count_mismatch", check_sequence("BBCS", count="3?"))

    def test_walk_without_four_balls_and_valid_walks(self) -> None:
        self.assertIn("walk_without_four_balls", check_sequence("BBBS", event="W"))
        self.assertIn("walk_without_four_balls", check_sequence("BBB", event="I"))
        self.assertIn("walk_without_four_balls", check_sequence("BB", event="IW"))

        self.assertNotIn("walk_without_four_balls", check_sequence("BBBB", event="W"))
        self.assertNotIn("walk_without_four_balls", check_sequence("BBBV", event="W"))
        self.assertNotIn("walk_without_four_balls", check_sequence("BBBI", event="IW"))
        self.assertNotIn("walk_without_four_balls", check_sequence("BBBP", event="I"))

    def test_strikeout_without_three_strikes_and_valid_strikeouts(self) -> None:
        self.assertIn("strikeout_without_three_strikes", check_sequence("CS", event="K"))
        self.assertIn("strikeout_without_three_strikes", check_sequence("CCF", event="K"))
        self.assertIn("strikeout_without_three_strikes", check_sequence("CCR", event="K"))

        self.assertNotIn("strikeout_without_three_strikes", check_sequence("CCT", event="K"))
        self.assertNotIn("strikeout_without_three_strikes", check_sequence("CCO", event="K"))
        self.assertNotIn("strikeout_without_three_strikes", check_sequence("CCL", event="K"))
        self.assertNotIn("strikeout_without_three_strikes", check_sequence("CCA", event="K"))

    def test_empty_sequence_skips_walk_and_strikeout_checks(self) -> None:
        self.assertEqual(check_sequence(""), [])
        self.assertNotIn("walk_without_four_balls", check_sequence("", event="W"))
        self.assertNotIn("walk_without_four_balls", check_sequence("", event="IW"))
        self.assertNotIn("strikeout_without_three_strikes", check_sequence("", event="K"))

    def test_optional_count_and_event_omitted(self) -> None:
        self.assertEqual(check_sequence("BBCC"), [])
        self.assertEqual(check_sequence("BBCS", event="S8"), [])


class TestNormalizeRetrosheet(unittest.TestCase):
    def test_all_ball_hbp_no_pitch_in_play_codes(self) -> None:
        self.assertEqual(
            normalize_retrosheet("BIPVHNXY"),
            ["ball", "ball", "ball", "auto_ball", "hbp", "no_pitch", "in_play", "in_play"],
        )

    def test_all_strike_and_foul_codes(self) -> None:
        self.assertEqual(
            normalize_retrosheet("CSMQKATOLFR"),
            [
                "strike",
                "strike",
                "strike",
                "strike",
                "strike",
                "auto_strike",
                "strike",
                "strike",
                "strike",
                "foul",
                "foul",
            ],
        )

    def test_modifiers_and_non_alpha_skipped(self) -> None:
        self.assertEqual(
            normalize_retrosheet("1+B*2.C3>(F)X /"),
            ["ball", "strike", "foul", "in_play"],
        )

    def test_empty_input(self) -> None:
        self.assertEqual(normalize_retrosheet(""), [])

    def test_modifiers_only_missing_pitch_codes(self) -> None:
        self.assertEqual(normalize_retrosheet("+*.123>()"), [])

    def test_unknown_code_U_or_letter_returns_none(self) -> None:
        self.assertIsNone(normalize_retrosheet("BU"))


class TestNormalizeStatcast(unittest.TestCase):
    def test_ball_and_auto_ball_descriptions(self) -> None:
        self.assertEqual(
            normalize_statcast(
                ["ball", "blocked_ball", "intent_ball", "pitchout", "automatic_ball"]
            ),
            ["ball", "ball", "ball", "ball", "auto_ball"],
        )

    def test_strike_and_auto_strike_descriptions(self) -> None:
        self.assertEqual(
            normalize_statcast(
                [
                    "called_strike",
                    "swinging_strike",
                    "swinging_strike_blocked",
                    "missed_bunt",
                    "foul_tip",
                    "bunt_foul_tip",
                    "foul_bunt",
                    "automatic_strike",
                ]
            ),
            [
                "strike",
                "strike",
                "strike",
                "strike",
                "strike",
                "strike",
                "strike",
                "auto_strike",
            ],
        )

    def test_foul_hbp_and_hit_into_play_prefix(self) -> None:
        self.assertEqual(
            normalize_statcast(
                [
                    "foul",
                    "foul_pitchout",
                    "hit_by_pitch",
                    "hit_into_play",
                    "hit_into_play_score",
                    "hit_into_play_no_out",
                ]
            ),
            ["foul", "foul", "hbp", "in_play", "in_play", "in_play"],
        )

    def test_empty_input(self) -> None:
        self.assertEqual(normalize_statcast([]), [])

    def test_mixed_sequence_preserves_order(self) -> None:
        self.assertEqual(
            normalize_statcast(["ball", "called_strike", "foul", "hit_into_play_score"]),
            ["ball", "strike", "foul", "in_play"],
        )

    def test_unknown_or_missing_description_returns_none(self) -> None:
        self.assertIsNone(normalize_statcast(["ball", "unknown_desc"]))
        self.assertIsNone(normalize_statcast(["ball", None]))


class TestAlignPitches(unittest.TestCase):
    def test_hidden_misalignment_same_final_different_middle(self) -> None:
        a = ["ball", "strike", "in_play"]
        b = ["strike", "ball", "in_play"]

        res = align_pitches(a, b)

        self.assertTrue(res["final_equal"])
        self.assertTrue(res["same_length"])
        self.assertEqual(res["first_divergence"], 1)
        self.assertIn("hidden_misalignment", res["flags"])
        self.assertNotIn("length_mismatch", res["flags"])

    def test_length_mismatch_triggers_flag(self) -> None:
        a = ["strike", "ball", "in_play"]
        b = ["ball", "in_play"]

        res = align_pitches(a, b)

        self.assertFalse(res["final_equal"])
        self.assertFalse(res["same_length"])
        self.assertEqual(res["first_divergence"], 1)
        self.assertIn("length_mismatch", res["flags"])
        self.assertNotIn("hidden_misalignment", res["flags"])

    def test_identical_with_foul_at_two_strikes_no_flags(self) -> None:
        seq = ["ball", "strike", "foul", "foul", "in_play"]

        res = align_pitches(seq, list(seq))

        self.assertTrue(res["final_equal"])
        self.assertTrue(res["same_length"])
        self.assertIsNone(res["first_divergence"])
        self.assertEqual(res["flags"], [])

    def test_auto_ball_and_auto_strike_match_count_progression(self) -> None:
        a = ["auto_ball", "auto_strike", "in_play"]
        b = ["ball", "strike", "in_play"]

        res = align_pitches(a, b)

        self.assertTrue(res["final_equal"])
        self.assertTrue(res["same_length"])
        self.assertIsNone(res["first_divergence"])
        self.assertEqual(res["flags"], [])

    def test_same_length_different_final_count(self) -> None:
        a = ["ball", "ball", "in_play"]
        b = ["ball", "strike", "in_play"]

        res = align_pitches(a, b)

        self.assertFalse(res["final_equal"])
        self.assertTrue(res["same_length"])
        self.assertEqual(res["first_divergence"], 2)
        self.assertNotIn("hidden_misalignment", res["flags"])
        self.assertNotIn("length_mismatch", res["flags"])

    def test_empty_inputs(self) -> None:
        res = align_pitches([], [])

        self.assertTrue(res["final_equal"])
        self.assertTrue(res["same_length"])
        self.assertIsNone(res["first_divergence"])
        self.assertEqual(res["flags"], [])

    def test_one_side_empty_triggers_length_mismatch(self) -> None:
        res = align_pitches(["ball"], [])

        self.assertFalse(res["final_equal"])
        self.assertFalse(res["same_length"])
        self.assertIn("length_mismatch", res["flags"])
        self.assertNotIn("hidden_misalignment", res["flags"])

    def test_unknown_class_raises(self) -> None:
        with self.assertRaises(ValueError):
            align_pitches([None], ["ball"])


class TestResumedGames(unittest.TestCase):
    def test_crosses_week_and_month_stats_api_response(self) -> None:
        schedule = {
            "dates": [
                {
                    "date": "2025-04-28",
                    "games": [
                        {
                            "gamePk": 9001,
                            "officialDate": "2025-04-28",
                            "resumeGameDate": "2025-05-05",
                            "gameDate": "2025-04-28T23:00:00Z",
                        }
                    ],
                },
                {
                    "date": "2025-05-05",
                    "games": [
                        {
                            "gamePk": 9001,
                            "officialDate": "2025-04-28",
                            "resumedFromDate": "2025-04-28",
                            "gameDate": "2025-05-05T18:00:00Z",
                        }
                    ],
                },
            ]
        }

        res = resumed_games(schedule)

        self.assertEqual(
            res,
            [
                {
                    "gamePk": 9001,
                    "officialDate": "2025-04-28",
                    "completedDate": "2025-05-05",
                    "days_late": 7,
                    "crosses_week": True,
                    "crosses_month": True,
                }
            ],
        )

    def test_crosses_week_only_sunday_to_monday(self) -> None:
        games = [
            {
                "gamePk": 9002,
                "officialDate": "2025-04-06",
                "resumeGameDate": "2025-04-07",
            },
            {
                "gamePk": 9002,
                "officialDate": "2025-04-06",
                "resumedFromDate": "2025-04-06",
                "gameDate": "2025-04-07T20:00:00Z",
            },
        ]

        res = resumed_games(games)

        self.assertEqual(
            res,
            [
                {
                    "gamePk": 9002,
                    "officialDate": "2025-04-06",
                    "completedDate": "2025-04-07",
                    "days_late": 1,
                    "crosses_week": True,
                    "crosses_month": False,
                }
            ],
        )

    def test_crosses_month_only_same_week(self) -> None:
        games = [
            {
                "gamePk": 9003,
                "officialDate": "2025-04-30",
                "resumeGameDate": "2025-05-01",
            },
            {
                "gamePk": 9003,
                "officialDate": "2025-04-30",
                "resumedFromDate": "2025-04-30",
                "gameDate": "2025-05-01T18:00:00Z",
            },
        ]

        res = resumed_games(games)

        self.assertEqual(
            res,
            [
                {
                    "gamePk": 9003,
                    "officialDate": "2025-04-30",
                    "completedDate": "2025-05-01",
                    "days_late": 1,
                    "crosses_week": False,
                    "crosses_month": True,
                }
            ],
        )

    def test_same_week_same_month_not_crossing(self) -> None:
        games = [
            {
                "gamePk": 9004,
                "officialDate": "2025-04-07",
                "resumeGameDate": "2025-04-09",
            },
            {
                "gamePk": 9004,
                "officialDate": "2025-04-07",
                "resumedFromDate": "2025-04-07",
                "gameDate": "2025-04-09T18:00:00Z",
            },
        ]

        res = resumed_games(games)

        self.assertEqual(
            res,
            [
                {
                    "gamePk": 9004,
                    "officialDate": "2025-04-07",
                    "completedDate": "2025-04-09",
                    "days_late": 2,
                    "crosses_week": False,
                    "crosses_month": False,
                }
            ],
        )

    def test_missing_resume_game_date_falls_back_to_utc_game_date(self) -> None:
        games = [
            {
                "gamePk": 9005,
                "officialDate": "2025-04-10",
            },
            {
                "gamePk": 9005,
                "officialDate": "2025-04-10",
                "resumedFromDate": "2025-04-10",
                "gameDate": "2025-04-13T01:00:00Z",
            },
        ]

        res = resumed_games(games)

        self.assertEqual(
            res,
            [
                {
                    "gamePk": 9005,
                    "officialDate": "2025-04-10",
                    "completedDate": "2025-04-13",
                    "days_late": 3,
                    "crosses_week": False,
                    "crosses_month": False,
                }
            ],
        )

    def test_resume_game_date_takes_priority_over_continuation_game_date(self) -> None:
        games = [
            {
                "gamePk": 9006,
                "officialDate": "2025-04-10",
                "resumeGameDate": "2025-04-12",
            },
            {
                "gamePk": 9006,
                "officialDate": "2025-04-10",
                "resumedFromDate": "2025-04-10",
                "gameDate": "2025-04-13T01:00:00Z",
            },
        ]

        res = resumed_games(games)

        self.assertEqual(len(res), 1)
        self.assertEqual(res[0]["completedDate"], "2025-04-12")
        self.assertEqual(res[0]["days_late"], 2)

    def test_normal_game_and_empty_inputs(self) -> None:
        normal = [
            {
                "gamePk": 9010,
                "officialDate": "2025-04-15",
                "gameDate": "2025-04-15T18:00:00Z",
            }
        ]
        self.assertEqual(resumed_games(normal), [])
        self.assertEqual(resumed_games([]), [])
        self.assertEqual(resumed_games({"dates": []}), [])


class TestNotFinalAsOf(unittest.TestCase):
    def setUp(self) -> None:
        self.schedule = {
            "dates": [
                {
                    "date": "2025-04-10",
                    "games": [
                        {
                            "gamePk": 9021,
                            "officialDate": "2025-04-10",
                            "resumeGameDate": "2025-04-15",
                        },
                        {
                            "gamePk": 9022,
                            "officialDate": "2025-04-10",
                            "gameDate": "2025-04-10T18:00:00Z",
                        },
                    ],
                },
                {
                    "date": "2025-04-15",
                    "games": [
                        {
                            "gamePk": 9021,
                            "officialDate": "2025-04-10",
                            "resumedFromDate": "2025-04-10",
                            "gameDate": "2025-04-15T18:00:00Z",
                        }
                    ],
                },
            ]
        }

    def test_as_of_equals_official_date_included(self) -> None:
        self.assertEqual(list(not_final_as_of(self.schedule, "2025-04-10")), [9021])

    def test_as_of_between_official_and_completed_included(self) -> None:
        self.assertEqual(list(not_final_as_of(self.schedule, "2025-04-12")), [9021])
        self.assertEqual(list(not_final_as_of(self.schedule, "2025-04-14")), [9021])

    def test_as_of_before_official_date_excluded(self) -> None:
        self.assertEqual(list(not_final_as_of(self.schedule, "2025-04-09")), [])

    def test_as_of_equals_or_after_completed_date_excluded(self) -> None:
        self.assertEqual(list(not_final_as_of(self.schedule, "2025-04-15")), [])
        self.assertEqual(list(not_final_as_of(self.schedule, "2025-04-16")), [])

    def test_normal_game_excluded_and_flat_list_supported(self) -> None:
        flat_games = [
            game for date_entry in self.schedule["dates"] for game in date_entry["games"]
        ]
        res = list(not_final_as_of(flat_games, "2025-04-12"))
        self.assertIn(9021, res)
        self.assertNotIn(9022, res)

    def test_empty_inputs(self) -> None:
        self.assertEqual(list(not_final_as_of([], "2025-04-12")), [])
        self.assertEqual(list(not_final_as_of({"dates": []}, "2025-04-12")), [])

    def test_missing_resume_game_date_uses_game_date_fallback(self) -> None:
        games = [
            {"gamePk": 9023, "officialDate": "2025-04-10"},
            {
                "gamePk": 9023,
                "officialDate": "2025-04-10",
                "resumedFromDate": "2025-04-10",
                "gameDate": "2025-04-13T01:00:00Z",
            },
        ]
        self.assertEqual(list(not_final_as_of(games, "2025-04-12")), [9023])
        self.assertEqual(list(not_final_as_of(games, "2025-04-13")), [])


class TestChargedStrikeouts(unittest.TestCase):
    def test_two_strike_pinch_hit_strikeout_triggers_flag(self) -> None:
        pbp = {
            "allPlays": [
                {
                    "about": {"atBatIndex": 12},
                    "result": {"eventType": "strikeout"},
                    "matchup": {"batter": {"id": 9002}},
                    "playEvents": [
                        {"isPitch": True, "count": {"balls": 1, "strikes": 1}},
                        {"isPitch": True, "count": {"balls": 1, "strikes": 2}},
                        {
                            "isPitch": False,
                            "details": {"eventType": "offensive_substitution"},
                            "count": {"balls": 1, "strikes": 2},
                            "replacedPlayer": {"id": 9001},
                        },
                        {"isPitch": True, "count": {"balls": 1, "strikes": 3}},
                    ],
                }
            ]
        }

        self.assertEqual(
            charged_strikeouts(pbp),
            [
                {
                    "atBatIndex": 12,
                    "batter": 9002,
                    "charged": 9001,
                    "flag": "charged_differs",
                }
            ],
        )

    def test_strikeout_prefix_event_type_triggers_flag(self) -> None:
        pbp = {
            "allPlays": [
                {
                    "about": {"atBatIndex": 13},
                    "result": {"eventType": "strikeout_double_play"},
                    "matchup": {"batter": {"id": 9004}},
                    "playEvents": [
                        {"isPitch": True, "count": {"balls": 0, "strikes": 2}},
                        {
                            "isPitch": False,
                            "details": {"eventType": "offensive_substitution"},
                            "count": {"balls": 0, "strikes": 2},
                            "replacedPlayer": {"id": 9003},
                        },
                        {"isPitch": True, "count": {"balls": 0, "strikes": 3}},
                    ],
                }
            ]
        }

        self.assertEqual(
            charged_strikeouts(pbp),
            [
                {
                    "atBatIndex": 13,
                    "batter": 9004,
                    "charged": 9003,
                    "flag": "charged_differs",
                }
            ],
        )

    def test_missing_count_on_sub_falls_back_to_prev_pitch_count(self) -> None:
        pbp = {
            "allPlays": [
                {
                    "about": {"atBatIndex": 14},
                    "result": {"eventType": "strikeout"},
                    "matchup": {"batter": {"id": 9006}},
                    "playEvents": [
                        {"isPitch": True, "count": {"balls": 2, "strikes": 2}},
                        {
                            "isPitch": False,
                            "details": {"eventType": "offensive_substitution"},
                            "replacedPlayer": {"id": 9005},
                        },
                        {"isPitch": True, "count": {"balls": 2, "strikes": 3}},
                    ],
                }
            ]
        }

        self.assertEqual(
            charged_strikeouts(pbp),
            [
                {
                    "atBatIndex": 14,
                    "batter": 9006,
                    "charged": 9005,
                    "flag": "charged_differs",
                }
            ],
        )

    def test_one_strike_pinch_hit_strikeout_not_flagged(self) -> None:
        pbp = {
            "allPlays": [
                {
                    "about": {"atBatIndex": 15},
                    "result": {"eventType": "strikeout"},
                    "matchup": {"batter": {"id": 9008}},
                    "playEvents": [
                        {"isPitch": True, "count": {"balls": 1, "strikes": 1}},
                        {
                            "isPitch": False,
                            "details": {"eventType": "offensive_substitution"},
                            "count": {"balls": 1, "strikes": 1},
                            "replacedPlayer": {"id": 9007},
                        },
                        {"isPitch": True, "count": {"balls": 1, "strikes": 2}},
                        {"isPitch": True, "count": {"balls": 1, "strikes": 3}},
                    ],
                }
            ]
        }

        self.assertEqual(charged_strikeouts(pbp), [])

    def test_two_strike_pinch_hit_non_strikeout_not_flagged(self) -> None:
        pbp = {
            "allPlays": [
                {
                    "about": {"atBatIndex": 16},
                    "result": {"eventType": "single"},
                    "matchup": {"batter": {"id": 9010}},
                    "playEvents": [
                        {"isPitch": True, "count": {"balls": 0, "strikes": 2}},
                        {
                            "isPitch": False,
                            "details": {"eventType": "offensive_substitution"},
                            "count": {"balls": 0, "strikes": 2},
                            "replacedPlayer": {"id": 9009},
                        },
                    ],
                }
            ]
        }

        self.assertEqual(charged_strikeouts(pbp), [])

    def test_strikeout_without_substitution_not_flagged(self) -> None:
        pbp = {
            "allPlays": [
                {
                    "about": {"atBatIndex": 17},
                    "result": {"eventType": "strikeout"},
                    "matchup": {"batter": {"id": 9011}},
                    "playEvents": [
                        {"isPitch": True, "count": {"balls": 0, "strikes": 1}},
                        {"isPitch": True, "count": {"balls": 0, "strikes": 2}},
                        {"isPitch": True, "count": {"balls": 0, "strikes": 3}},
                    ],
                }
            ]
        }

        self.assertEqual(charged_strikeouts(pbp), [])

    def test_charged_equals_batter_not_listed(self) -> None:
        pbp = {
            "allPlays": [
                {
                    "about": {"atBatIndex": 18},
                    "result": {"eventType": "strikeout"},
                    "matchup": {"batter": {"id": 9012}},
                    "playEvents": [
                        {"isPitch": True, "count": {"balls": 0, "strikes": 2}},
                        {
                            "isPitch": False,
                            "details": {"eventType": "offensive_substitution"},
                            "count": {"balls": 0, "strikes": 2},
                            "replacedPlayer": {"id": 9012},
                        },
                        {"isPitch": True, "count": {"balls": 0, "strikes": 3}},
                    ],
                }
            ]
        }

        self.assertEqual(charged_strikeouts(pbp), [])

    def test_empty_all_plays(self) -> None:
        self.assertEqual(charged_strikeouts({"allPlays": []}), [])


if __name__ == "__main__":
    unittest.main()
