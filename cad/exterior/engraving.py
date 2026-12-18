"""Shallow, readable cuts viewed through the caseback (-Z)."""
from functools import lru_cache
import math

from build123d import Align, Axis, Compound, FontStyle, Location, Plane, Text, extrude


@lru_cache(maxsize=96)
def _letter(char, size, depth):
    outline = Text(char, size, font="Arial", font_style=FontStyle.BOLD,
                   align=(Align.CENTER, Align.CENTER))
    return extrude(outline, amount=depth + 0.02).mirror(Plane.YZ)


def rear_inscription(text, radius, degrees, z, size, *, inward=False, depth=0.045):
    """Place individual glyphs tangent to the arc. Keep spacing proportional."""
    glyphs = [_letter(c, size, depth) if c != " " else None for c in text]
    widths = [(g.bounding_box().size.X if g else size * 0.34) + size * 0.105 for g in glyphs]
    start = -sum(widths) / 2
    cutters = []
    for g, width in zip(glyphs, widths):
        angle = degrees + (-1 if inward else 1) * math.degrees((start + width / 2) / radius)
        start += width
        if g:
            a = math.radians(angle)
            pose = Location((radius * math.cos(a), radius * math.sin(a), z - 0.02))
            cutters.append(g.rotate(Axis.Z, angle - 90 + (180 if inward else 0)).moved(pose))
    return Compound(children=cutters)

