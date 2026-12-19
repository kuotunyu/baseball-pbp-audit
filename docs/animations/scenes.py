"""Explainer animations for baseball-pbp-audit, rendered with Manim Community.

All games and players are invented. Render, for example:
    manim -qm docs/animations/scenes.py AutomaticCodes
"""
from manim import (BLUE_C, DOWN, GREEN_C, GREY_B, GREY_D, LEFT, RED_C, RIGHT, UP, WHITE,
                   YELLOW_C, FadeIn, FadeOut, Indicate, Line, RoundedRectangle, Scene,
                   SurroundingRectangle, Text, Transform, VGroup, Write, config)

config.background_color = "#0f1117"
FONT = "Consolas"  # on Linux, set an installed monospace font


def label(s, size=26, color=WHITE):
    return Text(s, font=FONT, font_size=size, color=color)


def tile(code, color=BLUE_C):
    box = RoundedRectangle(corner_radius=0.12, width=0.9, height=0.9, color=color)
    return VGroup(box, label(code, 34, color).move_to(box))


class AutomaticCodes(Scene):
    """V is an automatic ball, A an automatic strike. Swap them and the walk disappears."""

    def construct(self):
        title = label("One letter, read the wrong way", 34).to_edge(UP)
        self.play(Write(title))
        seq = "BBBV"
        tiles = VGroup(*[tile(c) for c in seq]).arrange(RIGHT, buff=0.3).shift(UP * 1.0)
        head = label("Retrosheet pitch sequence   event: W (walk)", 22, GREY_B).next_to(tiles, UP, buff=0.35)
        self.play(FadeIn(head), FadeIn(tiles, lag_ratio=0.2))
        count = label("0-0", 44).next_to(tiles, DOWN, buff=0.7)
        self.play(FadeIn(count))
        for i, c in enumerate("1-0 2-0 3-0 4-0".split()):
            self.play(Indicate(tiles[i], color=YELLOW_C, scale_factor=1.15),
                      Transform(count, label(c, 44, GREEN_C if c == "4-0" else WHITE).move_to(count)),
                      run_time=0.6)
        ok = label("V = automatic ball  ->  ball four", 24, GREEN_C).next_to(count, DOWN)
        self.play(FadeIn(ok))
        self.wait(0.8)

        self.play(FadeOut(ok), Transform(count, label("0-0", 44).move_to(count)))
        bad = tile("A", RED_C).move_to(tiles[3])
        note = label("read as A\n(auto strike)", 20, RED_C).next_to(tiles, RIGHT, buff=0.3)
        self.play(Transform(tiles[3], bad), FadeIn(note))
        for i, c in enumerate("1-0 2-0 3-0 3-1".split()):
            self.play(Transform(count, label(c, 44, RED_C if c == "3-1" else WHITE).move_to(count)),
                      run_time=0.45)
        flag = VGroup(label('check_sequence("BBBA", "30", "W")', 22, GREY_B),
                      label("-> ['walk_without_four_balls']", 24, RED_C)).arrange(DOWN, buff=0.15)
        flag.next_to(count, DOWN, buff=0.45)
        self.play(FadeIn(flag))
        foot = label("Swapping A and V shifts every later pre-pitch count in the plate appearance.", 20, GREY_B)
        self.play(FadeIn(foot.to_edge(DOWN)))
        self.wait(2)


class HiddenMisalignment(Scene):
    """Two sources agree on the final count and still disagree about the middle."""

    def construct(self):
        title = label("Same ending, different story", 34).to_edge(UP)
        self.play(Write(title))
        rows = []
        for name, seq, y in (("source A", "BCFX", 1.4), ("source B", "CBFX", -0.6)):
            t = VGroup(*[tile(c) for c in seq]).arrange(RIGHT, buff=0.3).shift(UP * y + RIGHT * 0.8)
            n = label(name, 22, GREY_B).next_to(t, LEFT, buff=0.4)
            counts = []
            b = s = 0
            for c in seq:
                counts.append(f"{b}-{s}")
                if c == "B":
                    b += 1
                elif c in "CS" or (c == "F" and s < 2):
                    s += 1
            cl = VGroup(*[label(x, 20, GREY_B).next_to(t[i], DOWN, buff=0.12) for i, x in enumerate(counts)])
            if y < 0:
                cap = label("pre-pitch count", 18, GREY_B).next_to(cl, LEFT, buff=0.4).align_to(n, RIGHT)
                cl.add(cap)
            self.play(FadeIn(n), FadeIn(t, lag_ratio=0.15), FadeIn(cl, lag_ratio=0.15))
            rows.append((t, cl))
        end = label("final count 1-2 in both  ->  an end-of-PA check says: match", 22, GREEN_C).to_edge(DOWN).shift(UP * 0.9)
        self.play(FadeIn(end))
        self.wait(0.6)
        hi = VGroup(SurroundingRectangle(rows[0][1][1], color=RED_C),
                    SurroundingRectangle(rows[1][1][1], color=RED_C))
        self.play(FadeIn(hi), rows[0][1][1].animate.set_color(RED_C), rows[1][1][1].animate.set_color(RED_C))
        res = label("align_pitches(a, b) -> first_divergence 1, ['hidden_misalignment']", 22, RED_C)
        self.play(FadeOut(end), FadeIn(res.to_edge(DOWN).shift(UP * 0.9)))
        foot = label("Any per-pitch stat built on these counts would differ for pitch 2.", 20, GREY_B).to_edge(DOWN)
        self.play(FadeIn(foot))
        self.wait(2)


class SuspendedGame(Scene):
    """A game dated Saturday that was finished on Monday is not final on Sunday."""

    def construct(self):
        title = label("When is a game over?", 34).to_edge(UP)
        self.play(Write(title))
        days = "Mon Tue Wed Thu Fri Sat Sun Mon".split()
        cells = VGroup(*[VGroup(RoundedRectangle(corner_radius=0.1, width=1.3, height=1.0, color=GREY_D),
                                label(d, 22, GREY_B)) for d in days]).arrange(RIGHT, buff=0.12).shift(UP * 0.6)
        for c in cells:
            c[1].move_to(c[0])
        week = Line(cells[6].get_right() + RIGHT * 0.06 + UP * 0.7, cells[6].get_right() + RIGHT * 0.06 + DOWN * 0.7,
                    color=YELLOW_C)
        wk = label("new week", 18, YELLOW_C).next_to(week, UP, buff=0.05)
        self.play(FadeIn(cells, lag_ratio=0.1), FadeIn(week), FadeIn(wk))
        start = label("officialDate", 20, BLUE_C).next_to(cells[5], DOWN, buff=0.3)
        susp = label("suspended (rain)", 18, RED_C).next_to(start, DOWN, buff=0.1)
        self.play(cells[5][0].animate.set_color(BLUE_C), FadeIn(start), FadeIn(susp))
        fin = label("finished", 20, GREEN_C).next_to(cells[7], DOWN, buff=0.3)
        self.play(cells[7][0].animate.set_color(GREEN_C), FadeIn(fin))
        self.wait(0.5)
        asof = SurroundingRectangle(cells[6], color=WHITE, buff=0.06)
        q = label("A model run on Sunday that trusts officialDate\nassumes Saturday's game is already final.", 22).next_to(cells, DOWN, buff=1.5)
        self.play(FadeIn(asof), FadeIn(q))
        self.wait(0.8)
        res = VGroup(label('not_final_as_of(schedule, "Sunday")  ->  [the game]', 22, RED_C),
                     label("resumed_games(...)  ->  days_late 2, crosses_week True", 22, GREY_B)
                     ).arrange(DOWN, buff=0.15).to_edge(DOWN)
        self.play(FadeOut(q), FadeIn(res))
        self.wait(2)
