<h1 align="center">baseball-pbp-audit</h1>

<p align="center">
  <b>Your play-by-play parsed cleanly. Is it right?</b><br>
  Offline, dependency-free checks for the quiet errors in baseball play-by-play data:
  dropped games, misread pitch codes, misaligned sources, suspended games and Rule 9.15(b) strikeouts.
</p>

<p align="center">
  <a href="https://github.com/kuotunyu/baseball-pbp-audit/actions/workflows/tests.yml"><img alt="tests" src="https://github.com/kuotunyu/baseball-pbp-audit/actions/workflows/tests.yml/badge.svg?branch=main"></a>
  <img alt="python" src="https://img.shields.io/badge/python-3.10%E2%80%933.14-blue">
  <img alt="dependencies" src="https://img.shields.io/badge/dependencies-0-brightgreen">
  <a href="LICENSE"><img alt="license" src="https://img.shields.io/badge/license-MIT-green"></a>
  <a href="https://doi.org/10.5281/zenodo.25424748"><img alt="DOI" src="https://zenodo.org/badge/DOI/10.5281/zenodo.25424748.svg"></a>
</p>

<p align="center">
  <img src="docs/media/automatic-codes.png" width="720" alt="Reading an automatic ball (V) as an automatic strike (A) turns a walk into a 3-1 count">
</p>

Most of the errors below never reach you as an error. A batch pipeline that skips games its parser
cannot read still produces a tidy table; a pitch-code mix-up still produces counts; a suspended game
still has an `officialDate`. We met each of them while auditing Retrosheet event files and MLB Stats
API data, and this package turns them into small checks you can run on data you fetch yourself.
**It ships no data and fetches nothing.**

## Contents

- [Install](#install) · [What it checks](#what-it-checks) · [How it fits in your pipeline](#how-it-fits-in-your-pipeline) · [Quick start](#quick-start)
- [Three ideas in three animations](#three-ideas-in-three-animations) · [Reading the flags](#reading-the-flags) · [Why these checks](#why-these-checks) · [How it was tested](#how-it-was-tested) · [Citing](#citing) · [License and data notices](#license-and-data-notices)

## Install

```
pip install git+https://github.com/kuotunyu/baseball-pbp-audit
```

The import name is `pbpaudit`. Python 3.10+, standard library only.

## What it checks

| Check | Function | Input | Flags |
|---|---|---|---|
| **C1 Dropped games** | `coverage_gaps(expected, parsed, features)` | game ids you expected, game ids your parser produced, optional feature sets such as extra-inning games | `missing`, `unexpected`, `feature_<name>` when the gap lines up with one kind of game |
| **C2 Pitch-by-pitch counts** | `pitch_counts(seq)`, `check_sequence(seq, count, event)` | a Retrosheet pitch sequence, the record's count field and event | `unknown_pitch` (Retrosheet `U`), `unknown_code`, `after_terminal`, `count_mismatch`, `walk_without_four_balls`, `strikeout_without_three_strikes` (event checks cover walks and strikeouts only) |
| **C3 Cross-source alignment** | `align_pitches(a, b)` with `normalize_retrosheet`, `normalize_statcast` | one plate appearance from two sources | `hidden_misalignment` (same final count, different middle), `length_mismatch` (expected when one source records `A`, `V` or `N` and the other has no row for them) |
| **C4 Suspended games** | `resumed_games(schedule)`, `not_final_as_of(schedule, day)` | a Stats API `schedule` response | days late, `crosses_week`, `crosses_month`; games not final on a given day |
| **C5 Rule 9.15(b) strikeouts** | `charged_strikeouts(play_by_play)` | a Stats API `game/{pk}/playByPlay` response | `charged_differs`: a pinch hitter who entered with two strikes struck out, and the strikeout belongs to the replaced batter |

Every function only reports; nothing is corrected for you. Each flag is a reason to look, not a verdict.
Two caveats: when only one or two games are missing, every feature those games share is flagged,
so read `feature_*` flags together with the counts in `by_feature`; and when `resumed_games` has to
fall back to the resumed part's `gameDate`, that date is in UTC and can be one day later than the
local date.

**Relation to Chadwick.** From reading the source of [Chadwick](https://github.com/chadwickbureau/chadwick)
v0.12.0: for Retrosheet files it implements Rule 9.15(b) for strikeouts (`RESP_BAT_ID`), so C5 covers
only the Stats API side; it classifies pitch codes (keeping `A` and `V` out of pitch totals) but does
not rebuild the count before every pitch or compare it with the count field and event, which is what
C2 adds. We did not run Chadwick for this comparison.

## How it fits in your pipeline

```mermaid
flowchart TB
    subgraph you["Your data (fetched by you)"]
        S["Stats API schedule"]
        P["Stats API playByPlay"]
        E["Retrosheet event files"]
        C["Statcast pitch descriptions"]
        Y["Your parser's output"]
    end
    subgraph pkg["pbpaudit (offline, standard library)"]
        C1["coverage_gaps"]
        C2["pitch_counts / check_sequence"]
        C3["align_pitches"]
        C4["resumed_games / not_final_as_of"]
        C5["charged_strikeouts"]
    end
    S --> C1
    Y --> C1
    E --> C2
    E --> C3
    C --> C3
    S --> C4
    P --> C5
    C1 --> F["Flags for human review"]
    C2 --> F
    C3 --> F
    C4 --> F
    C5 --> F
```

The trickiest rule is which count a Retrosheet record's count field refers to. We worked it out on
real event files and then checked it on a season we had not used (see [How it was tested](#how-it-was-tested)):

```mermaid
flowchart TD
    A["pitch sequence + count field"] --> N{"substitution record (event NP)?"}
    N -- yes --> U0["accept the count after every listed pitch,<br/>or (older seasons) the count before the last pitch<br/>e.g. NP after CBBBS: count 32 or 31"]
    N -- no --> B{"did the plate appearance end on a pitch?<br/>(ball four, strike three, HBP, in play)"}
    B -- yes --> T["compare with the count before that pitch<br/>e.g. K on CSS+3: count 02"]
    B -- no --> L{"does the sequence end on a pitch code?"}
    L -- "yes (steal, wild pitch on that pitch)" --> T2["compare with the count before the last pitch<br/>e.g. SB2 on B>B: count 10"]
    L -- "no (ends on a pickoff marker)" --> U["compare with the count after every listed pitch<br/>e.g. PO1 on B1: count 10"]
```

## Quick start

```python
from pbpaudit import (coverage_gaps, check_sequence, align_pitches, normalize_retrosheet,
                      normalize_statcast, not_final_as_of, charged_strikeouts)

# C1: did the parser drop one kind of game?
coverage_gaps(expected_ids, parsed_ids, {"extra_innings": extra_inning_ids})["flags"]

# C2: one Retrosheet play record (fields 5, 6, 7 of a "play" line)
check_sequence("CBFS", "12", "K")          # []

# C3: the same plate appearance from Retrosheet and Statcast
align_pitches(normalize_retrosheet("BCFX"),
              normalize_statcast(["called_strike", "ball", "foul", "hit_into_play"]))

# C4: games dated on or before Sunday that were not finished by Sunday
not_final_as_of(schedule_response, "2025-05-04")

# C5: strikeouts charged to a replaced batter under Rule 9.15(b)
charged_strikeouts(play_by_play_response)
```

A full run on invented data, after installing: [`examples/synthetic_checks.py`](examples/synthetic_checks.py).
Note that Retrosheet's `K` (strike of unknown type) is counted as a strike even with two strikes,
so in older seasons a `K` that was really a foul can produce a flag.

## Three ideas in three animations

Rendered with [Manim](https://www.manim.community/) from [`docs/animations/scenes.py`](docs/animations/scenes.py). All games and players are invented.

**1. One letter, read the wrong way.** `V` is an automatic ball, `A` an automatic strike; neither is a thrown pitch. Swap them and a walk becomes a 3-1 count, and every later pre-pitch count in that plate appearance shifts.

<p align="center"><img src="docs/media/automatic-codes.gif" width="720" alt="automatic codes animation"></p>

**2. Same ending, different story.** Two sources agree that the plate appearance ended 1-2, so an end-of-PA comparison passes; the pre-pitch count of the second pitch still differs.

<p align="center"><img src="docs/media/hidden-misalignment.gif" width="720" alt="hidden misalignment animation"></p>

**3. When is a game over?** A game suspended on Saturday keeps Saturday as its `officialDate` even if it is finished on Monday. A model run on Sunday that trusts the date assumes a result it could not have known.

<p align="center"><img src="docs/media/suspended-game.gif" width="720" alt="suspended game animation"></p>

To re-render: `pip install manim`, then `manim -qm docs/animations/scenes.py SuspendedGame`.

## Reading the flags

A flag means the record disagrees with itself, not that the record is wrong. In Retrosheet files, most such disagreements are real events: an umpire awards a walk on three balls, or a batter stays at the plate after ball four, and the file says so in a `com` record next to the play. Before treating a flag as an error, read the comments around the record and check Retrosheet's [Pitch Count Mistakes](https://www.retrosheet.org/PitchCountMistakes.htm) page. `unknown_pitch` is not an error at all: Retrosheet uses `U` when the type of a pitch is not known.

## Why these checks

Each check comes from a case we worked through ourselves. Counts below are from our own audits;
the inputs are not included here.

- **C1.** One open-source parser, at a fixed commit, raised an error on every 2023–2025 regular-season game with play in the 10th inning or later: 201, 216 and 209 games, 626 in all. Run alone it would have stopped; with the per-game error isolation we had set up downstream, as batch pipelines commonly do, those 626 games simply went missing from the output.
- **C2.** Reading one open-source parser's source at a fixed commit, we found `A` and `V` handled the wrong way round. Re-implementing that reading on 2023–2025 Retrosheet sequences changes the pre-pitch count of 5,357 later pitches. This is a simulation; we did not run that parser or show that any site using it published wrong counts.
- **C3.** Enumerating every valid short pitch sequence and reading each with the correct code table and with `A` and `V` swapped gave 158 pairs that end on the same count but differ in the middle; a final-count comparison accepts all of them.
- **C4.** From 2015 to 2026, 36 regular-season games were played on two different days (a 37th was scheduled to resume but was made official instead, and is not listed); 6 were finished more than 7 days after their `officialDate` (up to 142 days), and 7 crossed a Monday-start week.
- **C5.** In a 2022–2025 sample of 66 plate appearances with a mid-PA batter change, 16 ended in a strikeout after a pinch hitter entered with two strikes. Taking the batter on the final pitch from one source would have charged 9 of those strikeouts to the wrong player.

## How it was tested

- **Two test suites.** 27 tests written with the implementation, and 72 black-box tests written by a separate author from the written specification only, without seeing the code (3 of them were later completed by us once the specification settled the cases they had left open). Questions the black-box author raised about the specification exposed two real bugs, both fixed before release: the count compared at the wrong pitch when a code followed strike three, and a pinch runner taken for a pinch hitter. An independent pre-release review found three more (substitution records, two pinch hitters in one plate appearance, and a resumption that was never played), also fixed and tested.
- **Real data, kept local.** The count rule was worked out on two Retrosheet home-team files, then checked on the full 2019 season, which we had not looked at: 222,052 play records (30,025 of them substitution records) produced 41 flags (0.02%). Every flagged record we inspected was one whose own sequence, count field and event disagree, for example four balls followed by a ball in play. Swapping `A` and `V` in the 43 records of one 2024 home-team file that contain them flagged all 43.
- **Every season from 1988 to 2025.** 7,905,892 play records (6,945,805 with a pitch sequence). The first run, with 0.1.0, flagged 888 records. 707 of them were Retrosheet's `U` (an unknown pitch), which 0.2.0 reports as `unknown_pitch` instead of `unknown_code`, and 55 were substitution records written in an older count convention, which 0.2.0 accepts. With 0.2.0, 833 records are flagged: 707 `unknown_pitch`, 81 substitution records whose count fits neither convention, and 45 regular play records whose sequence, count and event disagree. Reading those 45 by hand: 42 have a `com` record next to them explaining what happened (an umpire who lost track of the count), 2 are listed on Retrosheet's [Pitch Count Mistakes](https://www.retrosheet.org/PitchCountMistakes.htm) page, and 1 looked like a coding error and was [reported](https://github.com/chadwickbureau/retrosheet/issues/36).
- CI runs the tests and the example on Python 3.10 to 3.14.

## Citing

If these checks help your work, please cite the archived software:
[doi.org/10.5281/zenodo.25424748](https://doi.org/10.5281/zenodo.25424748) (all versions; each release also has its own DOI).
`CITATION.cff` in this repository gives the same metadata.

## License and data notices

### Software license
The source code, synthetic examples and animations in this repository are released under the
[MIT License](LICENSE). The license covers only original code and synthetic fixtures; it grants
no rights to any third-party data. All ids in tests, examples and animations are invented.

### Unofficial project
This is an independent, unofficial tool. It is not affiliated with, endorsed by or sponsored by
Major League Baseball, MLB Advanced Media, L.P. (MLBAM), any MLB club, Retrosheet or the Chadwick
Baseball Bureau. All trademarks belong to their owners.

### MLB Stats API and Baseball Savant data
This repository does not include or redistribute any MLB Stats API or Baseball Savant data. Data
you retrieve from them is subject to MLBAM's notice at <http://gdx.mlb.com/components/copyright.txt>,
which permits only individual, non-commercial, non-bulk use without written authorization from
MLBAM. You are responsible for complying with it.

### Retrosheet
The real-data testing described above used Retrosheet event files, which are not included here:

> The information used here was obtained free of charge from and is copyrighted by Retrosheet.
> Interested parties may contact Retrosheet at "www.retrosheet.org".

### No warranty
The checks flag records for human review. They do not establish that any source, parser or
official score is wrong.
