"""Trusted Manim Community templates driven by declarative guide storyboards.

This module is executed by the Manim CLI, never imported by normal Techlingo runs.
The model supplies JSON data only; executable Python remains repository-owned.
"""

from __future__ import annotations

import json
import os

from manim import DOWN, FadeIn, FadeOut, Scene, Text, VGroup


class GuideStoryboardScene(Scene):
    def construct(self):
        source = os.environ["TECHLINGO_MANIM_STORYBOARD"]
        block = json.loads(open(source, encoding="utf-8").read())
        title = Text(block["title"], font_size=42).to_edge(DOWN, buff=6.1)
        self.play(FadeIn(title), run_time=.5)
        current = None
        for beat in block["storyboard"]:
            labels = beat.get("object_labels") or [beat["caption"]]
            group = VGroup(*[Text(value, font_size=32) for value in labels]).arrange(DOWN, buff=.35)
            if current is not None:
                self.play(FadeOut(current), run_time=.35)
            self.play(FadeIn(group), run_time=.5)
            self.wait(max(.2, float(beat["duration_seconds"]) - .85))
            current = group
        if current is not None:
            self.play(FadeOut(current), run_time=.35)
        self.play(FadeOut(title), run_time=.35)
