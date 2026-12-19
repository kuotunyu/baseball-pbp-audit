"""End-to-end run of every check on invented data (no real ids, no network)."""
from pbpaudit import (align_pitches, charged_strikeouts, check_sequence, coverage_gaps,
                      normalize_retrosheet, normalize_statcast, not_final_as_of, pitch_counts,
                      resumed_games)

print("C1  coverage: a parser that silently drops every extra-inning game")
expected = [f"TST2025040{d}0" for d in range(1, 9)]
extra = {"TST202504030", "TST202504070"}
parsed = [g for g in expected if g not in extra]
print("   ", coverage_gaps(expected, parsed, {"extra_innings": extra})["flags"])

print("C2  pitch counts: 'BBBV' is a walk; read with A and V swapped it is not")
print("   ", [r[:3] for r in pitch_counts("BBBV")])
print("    correct:", check_sequence("BBBV", "30", "W"), " swapped:", check_sequence("BBBA", "30", "W"))

print("C3  alignment: same final count, different order in the middle")
a = normalize_retrosheet("BCFX")
b = normalize_statcast(["called_strike", "ball", "foul", "hit_into_play"])
print("   ", align_pitches(a, b))

print("C4  suspended game: officialDate Saturday, finished Monday")
schedule = {"dates": [{"games": [
    {"gamePk": 9001, "officialDate": "2025-05-03", "resumeGameDate": "2025-05-05"},
    {"gamePk": 9001, "officialDate": "2025-05-03", "resumedFromDate": "2025-05-03",
     "gameDate": "2025-05-05T18:10:00Z"}]}]}
print("   ", resumed_games(schedule))
print("    not final as of Sunday:", not_final_as_of(schedule, "2025-05-04"))

print("C5  Rule 9.15(b): pinch hitter enters with two strikes and strikes out")
pbp = {"allPlays": [{"about": {"atBatIndex": 41}, "result": {"eventType": "strikeout"},
                     "matchup": {"batter": {"id": 9102}},
                     "playEvents": [
                         {"isPitch": True, "count": {"balls": 1, "strikes": 2}},
                         {"details": {"eventType": "offensive_substitution"},
                          "player": {"id": 9102}, "replacedPlayer": {"id": 9101}},
                         {"isPitch": True, "count": {"balls": 1, "strikes": 3}}]}]}
print("   ", charged_strikeouts(pbp))
