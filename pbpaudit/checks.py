"""Offline checks for play-by-play data. Each function returns flags for human review;
nothing is corrected automatically. Standard library only."""
from datetime import date as _date

# ---------------------------------------------------------------- C1 coverage

def coverage_gaps(expected, parsed, features=None):
    """Compare the games you expected with the games a parser produced.

    ``features`` maps a name to a set of game ids (e.g. games that went to extra
    innings). A feature is flagged when every expected game with it is missing, or
    when every missing game has it, the signature of a parser that silently drops
    one kind of game.
    """
    exp, got = set(expected), set(parsed)
    missing, unexpected = exp - got, got - exp
    flags = (["missing"] if missing else []) + (["unexpected"] if unexpected else [])
    by_feature = {}
    for name, ids in (features or {}).items():
        ids = set(ids) & exp
        miss = len(ids & missing)
        share = miss / len(missing) if missing else 0.0
        by_feature[name] = {"n": len(ids), "missing": miss, "share_of_missing": share}
        if missing and ((ids and miss == len(ids)) or miss == len(missing)):
            flags.append("feature_" + name)
    return {"missing": sorted(missing, key=str), "unexpected": sorted(unexpected, key=str),
            "by_feature": by_feature, "flags": flags}

# ---------------------------------------------------------- C2 pitch counts

_BALL = set("BIPV")
_STRIKE = set("CSMQKATOL")      # always add a strike (T, O, L can be strike three)
_FOUL = set("FR")               # strike only before two strikes
_INPLAY = set("XY")
_NOCHANGE = set("N")
_NOT_THROWN = set("AVN")
_KNOWN = _BALL | _STRIKE | _FOUL | _INPLAY | _NOCHANGE | {"H"}


def pitch_counts(sequence):
    """Pre-pitch count for every pitch code in a Retrosheet pitch sequence.

    Returns ``[(code, balls_before, strikes_before, thrown), ...]``; modifiers and
    non-pitch markers are skipped. ``A`` (automatic strike), ``V`` (automatic ball)
    and ``N`` (no pitch) have ``thrown`` False. Returns None when the sequence has
    ``U`` (unknown pitch) or a letter outside the code list.
    """
    balls = strikes = 0
    out = []
    for c in sequence or "":
        if not c.isalpha():
            continue
        if c not in _KNOWN:
            return None
        out.append((c, balls, strikes, c not in _NOT_THROWN))
        if c in _BALL:
            balls += 1
        elif c in _STRIKE or (c in _FOUL and strikes < 2):
            strikes += 1
    return out


def check_sequence(sequence, count=None, event=None):
    """Flags for one play record's pitch sequence.

    ``count`` is the record's count field. For substitution records (event ``NP``) and
    sequences ending on a marker such as a pickoff throw, it is compared with the count after
    every listed pitch; otherwise with the count before the pitch on which the event happened
    (the pitch that ended the plate appearance, or the last pitch listed). Event checks are skipped when the sequence is empty.
    """
    rows = pitch_counts(sequence)
    if rows is None:
        letters = {c for c in (sequence or "") if c.isalpha()}
        # U is Retrosheet's own code for an unknown pitch: the count cannot be rebuilt, but the
        # record is not wrong. Anything else is a letter outside the code list.
        return ["unknown_code"] if letters - _KNOWN - {"U"} else ["unknown_pitch"]
    flags = []
    balls = strikes = 0
    ended = False
    event_row = rows[-1] if rows else None
    for code, b, s, _ in rows:
        if ended:
            flags.append("after_terminal")
            break
        event_row = (code, b, s)
        balls, strikes = b, s
        if code in _BALL:
            balls += 1
        elif code in _STRIKE or (code in _FOUL and strikes < 2):
            strikes += 1
        if code in "HXY" or balls >= 4 or strikes >= 3:
            ended = True
    count = count if isinstance(count, str) else None
    if count and rows and len(count) == 2:
        # The count field is the count when the event happened: before the last pitch when
        # the sequence ends on a pitch code (the event happened on that pitch), and after
        # every listed pitch when it ends on a marker such as a pickoff throw ("B1"), unless
        # the plate appearance already ended on a pitch (a catcher throw after strike three).
        tail = sequence.rstrip()[-1:]
        if event == "NP":
            # Substitution records: recent seasons give the count after every listed pitch;
            # some older ones give the count before the last pitch. Accept either.
            candidates = [(balls, strikes), event_row[1:3]]
        else:
            candidates = [event_row[1:3] if (ended or tail.isalpha()) else (balls, strikes)]

        def agrees(at_event):
            return all(int(w) == h for w, h in zip(count, at_event) if w in "0123456789")

        if not any(agrees(c) for c in candidates):
            flags.append("count_mismatch")
    if event and rows:
        head = event.split("/")[0].split(".")[0].rstrip("!#?")
        base = head.split("+")[0]
        if base in ("W", "I", "IW") and balls < 4:
            flags.append("walk_without_four_balls")
        if base == "K" or base.startswith("K") and base[1:].isdigit():
            if strikes < 3:
                flags.append("strikeout_without_three_strikes")
    return flags

# --------------------------------------------------------- C3 alignment

_RS_CLASS = {**{c: "ball" for c in "BIP"}, "V": "auto_ball", "A": "auto_strike", "N": "no_pitch",
             **{c: "strike" for c in "CSMQKTOL"}, "F": "foul", "R": "foul", "X": "in_play",
             "Y": "in_play", "H": "hbp"}
_SC_CLASS = {"ball": "ball", "blocked_ball": "ball", "intent_ball": "ball", "pitchout": "ball",
             "called_strike": "strike", "swinging_strike": "strike",
             "swinging_strike_blocked": "strike", "swinging_pitchout": "strike", "missed_bunt": "strike", "foul_tip": "strike",
             "bunt_foul_tip": "strike", "foul_bunt": "strike", "foul": "foul",
             "foul_pitchout": "foul", "hit_by_pitch": "hbp", "automatic_ball": "auto_ball",
             "automatic_strike": "auto_strike"}


def normalize_retrosheet(sequence):
    """Retrosheet pitch codes to classes; None if any code is unknown (or U)."""
    rows = pitch_counts(sequence)
    return None if rows is None else [_RS_CLASS[r[0]] for r in rows]


def normalize_statcast(descriptions):
    """Statcast ``description`` values to classes; None if any value is not recognised."""
    out = []
    for d in descriptions or []:
        k = "in_play" if isinstance(d, str) and d.startswith("hit_into_play") else _SC_CLASS.get(d)
        if k is None:
            return None
        out.append(k)
    return out


_CLASSES = {"ball", "strike", "foul", "in_play", "hbp", "auto_ball", "auto_strike", "no_pitch"}


def _class_counts(classes):
    balls = strikes = 0
    out = []
    for k in classes:
        if k not in _CLASSES:
            raise ValueError(f"unknown pitch class: {k!r}")
        out.append((balls, strikes))
        if k in ("ball", "auto_ball"):
            balls += 1
        elif k in ("strike", "auto_strike") or (k == "foul" and strikes < 2):
            strikes += 1
    out.append((balls, strikes))
    return out


def align_pitches(a, b):
    """Compare two sources' classes for the same plate appearance.

    Flags ``hidden_misalignment`` when the final counts agree but some pre-pitch
    count differs, which an end-of-PA comparison would miss.
    """
    ca, cb = _class_counts(a or []), _class_counts(b or [])
    final_equal = ca[-1] == cb[-1]
    first = next((i for i, (x, y) in enumerate(zip(ca[:-1], cb[:-1])) if x != y), None)
    flags = []
    if final_equal and first is not None:
        flags.append("hidden_misalignment")
    if len(a or []) != len(b or []):
        flags.append("length_mismatch")
    return {"final_equal": final_equal, "same_length": len(a or []) == len(b or []),
            "first_divergence": first, "flags": flags}

# ----------------------------------------------------- C4 suspended games

def _games(schedule):
    if isinstance(schedule, dict):
        return [g for d in schedule.get("dates", []) for g in d.get("games", [])]
    return list(schedule or [])


def resumed_games(schedule):
    """Suspended games and the date they were actually completed.

    A game whose parts are marked "Completed Early" (a resumption was scheduled but the game was
    made official instead) is not listed. When ``completedDate`` falls back to the resumed part's
    ``gameDate``, that is a UTC date and can be one day later than the local date.
    """
    parts = {}
    for g in _games(schedule):
        pk = g.get("gamePk")
        if pk is not None and (g.get("resumeGameDate") or g.get("resumedFromDate")):
            parts.setdefault(pk, []).append(g)
    completed_early = {pk for pk, gs in parts.items()
                       if any(str((g.get("status") or {}).get("detailedState", "")).startswith("Completed Early")
                              for g in gs)}
    out = []
    for pk, gs in parts.items():
        if pk in completed_early:       # resumption was scheduled but never played
            continue
        official = min((g.get("officialDate") for g in gs if g.get("officialDate")), default=None)
        done = next((g["resumeGameDate"] for g in gs if g.get("resumeGameDate")), None)
        if done is None:
            done = next((g["gameDate"][:10] for g in gs
                         if g.get("resumedFromDate") and g.get("gameDate")), None)
        if not official or not done:
            continue
        try:
            o, c = _date.fromisoformat(official[:10]), _date.fromisoformat(done[:10])
        except (TypeError, ValueError):
            continue
        out.append({"gamePk": pk, "officialDate": o.isoformat(), "completedDate": c.isoformat(),
                    "days_late": (c - o).days,
                    "crosses_week": c.isocalendar()[:2] != o.isocalendar()[:2],
                    "crosses_month": (c.year, c.month) != (o.year, o.month)})
    return sorted(out, key=lambda r: (r["officialDate"], str(r["gamePk"])))


def not_final_as_of(schedule, as_of):
    """gamePks whose officialDate is on or before ``as_of`` but which finished after it."""
    day = str(as_of)[:10]
    return [r["gamePk"] for r in resumed_games(schedule)
            if r["officialDate"] <= day < r["completedDate"]]

# --------------------------------------------- C5 charged strikeouts

def charged_strikeouts(play_by_play):
    """Strikeouts where a pinch hitter entered with two strikes (Rule 9.15(b)).

    Pinch-hit substitutions are traced back from the batter on the final pitch, so a pinch
    runner entering during the plate appearance is ignored. The strikeout is charged to the
    first batter in that chain who was replaced with two strikes; rows are returned only when
    that differs from ``matchup.batter``.
    """
    plays = play_by_play.get("allPlays") if isinstance(play_by_play, dict) else None
    out = []
    for p in plays or []:
        if not isinstance(p, dict):
            continue
        if not str((p.get("result") or {}).get("eventType", "")).startswith("strikeout"):
            continue
        batter = ((p.get("matchup") or {}).get("batter") or {}).get("id")
        strikes, subs = 0, []
        for e in p.get("playEvents") or []:
            if not isinstance(e, dict):
                continue
            if (e.get("details") or {}).get("eventType") == "offensive_substitution":
                s = (e.get("count") or {}).get("strikes", strikes)
                subs.append(((e.get("player") or {}).get("id"),
                             (e.get("replacedPlayer") or {}).get("id"), s))
            elif e.get("isPitch") and isinstance(e.get("count"), dict):
                strikes = e["count"].get("strikes", strikes)
        chain, current = [], batter
        for entering, replaced, s in reversed(subs):
            if replaced is None:
                continue
            if entering is None or entering == current:
                chain.append((replaced, s))
                current = replaced
        charged = next((r for r, s in reversed(chain) if s == 2), None)
        if charged is not None and charged != batter:
            out.append({"atBatIndex": (p.get("about") or {}).get("atBatIndex"), "batter": batter,
                        "charged": charged, "flag": "charged_differs"})
    return out
