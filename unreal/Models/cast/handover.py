"""Where the child is while somebody carries him in and lays him in somebody else's arms. No bpy.

Both casts read this, so that hands and child stay together: the child follows it, and the arms reach for him.
"""
import math
from dataclasses import dataclass

from .timeline import Walk, lerp, part, smoothstep, turn


@dataclass(frozen=True)
class Child:
    """The middle of the child on the stage, how high it is, which way his crown points, and how far he has gone over."""

    x: float
    y: float
    up: float
    crown_deg: float
    over: float


class Handover:
    """The one who gives holds his head in the left arm, the one who takes in the right. So he turns little on the way."""

    def __init__(self, figures, ahead, up):
        """`ahead` and `up` say how far before the body and how high the child lies in somebody's arms."""
        by_pose = {m['pose']: m for m in figures}
        self.giver, self.taker = Walk(by_pose['carrying-child']), Walk(by_pose['taking-child'])
        self.ahead, self.up = ahead, up

    def _held(self, walk, m, side):
        (x, y), facing = walk.at(m), walk.turned(m)
        a = math.radians(facing)
        return (x + self.ahead * math.sin(a), y + self.ahead * math.cos(a)), facing + 90 * side

    def child(self, m):
        over = smoothstep(part(m.giving, 0.34, 0.72))
        (here, crown), (there, other) = self._held(self.giver, m, -1), self._held(self.taker, m, 1)
        x, y = lerp(here, there, over)
        return Child(x, y, self.up + 0.03 * math.sin(math.pi * over), turn(crown, other, over), over)

    @staticmethod
    def gives(m):
        """How far the hands of the giver have left the child."""
        return smoothstep(part(m.giving, 0.68, 0.98))

    @staticmethod
    def takes(m):
        """How far the hands of the taker have come under him."""
        return smoothstep(part(m.giving, 0.0, 0.36))

    @staticmethod
    def reaching(m):
        """1 while he is between them."""
        return smoothstep(part(m.giving, 0.02, 0.4)) * (1 - smoothstep(part(m.giving, 0.6, 0.95)))

    def seen_by(self, walk, m):
        """The child as somebody sees him: how far to their right, how far ahead, and the direction of his crown in the same two."""
        child, (x, y), a = self.child(m), walk.at(m), math.radians(walk.turned(m))
        dx, dy, crown = child.x - x, child.y - y, math.radians(child.crown_deg) - a
        return dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a), (math.sin(crown), math.cos(crown))


def lying(crown_deg):
    """How far to turn somebody who lies along x with his crown at -x, in radians, to bring it to a direction of the stage."""
    a = math.radians(crown_deg)
    return math.atan2(math.cos(a), math.sin(a)) - math.pi
