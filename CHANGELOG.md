# Changelog

## 0.2.0 (2026-12-20)

- `check_sequence` now returns `unknown_pitch` for Retrosheet's `U` (a pitch whose type is unknown)
  and keeps `unknown_code` for letters outside the code list. On every Retrosheet season from 1988
  to 2025, `U` accounted for 707 of 888 flagged records; they are gaps in the record, not errors.
- For substitution records (`NP`), the count field may give either the count after every listed
  pitch (recent seasons) or the count before the last pitch (some older seasons); both are accepted.
- README: new "Reading the flags" section (check `com` records and Retrosheet's Pitch Count Mistakes
  page before treating a flag as an error) and results from every season from 1988 to 2025.

## 0.1.0 (2026-12-20)

- Five checks: `coverage_gaps`; `pitch_counts` and `check_sequence`; `align_pitches` with
  `normalize_retrosheet` and `normalize_statcast`; `resumed_games` and `not_final_as_of`;
  `charged_strikeouts`.
- 99 unit tests (27 written with the code, 72 black-box from the specification).
