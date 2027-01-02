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
        self.stays = 'cradling' in by_pose  # one person holds him all the time
        giver = by_pose['cradling'] if self.stays else by_pose['carrying-child']
        self.giver, self.taker = Walk(giver), Walk(giver if self.stays else by_pose['taking-child'])
        self.ahead, self.up = ahead, up

    def gone(self, m):
        """How much of the hand-over is done."""
        return 0.0 if self.stays else m.giving

    def _held(self, walk, m, side):
        (x, y), facing = walk.at(m), walk.turned(m)
        a = math.radians(facing)
        return (x + self.ahead * math.sin(a), y + self.ahead * math.cos(a)), facing + 90 * side

    def child(self, m):
        over = smoothstep(part(self.gone(m), 0.34, 0.72))
        (here, crown), (there, other) = self._held(self.giver, m, -1), self._held(self.taker, m, 1)
        x, y = lerp(here, there, over)
        return Child(x, y, self.up + 0.03 * math.sin(math.pi * over), turn(crown, other, over), over)

    def gives(self, m):
        """How far the hands of the giver have left the child."""
        return smoothstep(part(self.gone(m), 0.68, 0.98))

    def takes(self, m):
        """How far the hands of the taker have come under him."""
        return smoothstep(part(self.gone(m), 0.0, 0.36))

    def reaching(self, m):
        """1 while he is between them."""
        return smoothstep(part(self.gone(m), 0.02, 0.4)) * (1 - smoothstep(part(self.gone(m), 0.6, 0.95)))

    def seen_by(self, walk, m):
        """The child as somebody sees him: how far to their right, how far ahead, and the direction of his crown in the same two."""
        child, (x, y), a = self.child(m), walk.at(m), math.radians(walk.turned(m))
        dx, dy, crown = child.x - x, child.y - y, math.radians(child.crown_deg) - a
        return dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a), (math.sin(crown), math.cos(crown))



class Meeting(Handover):
    """A hand-over drawn large, for the storybook people: she holds him out on her two hands, for a moment both of them
    hold him, and then he is drawn in. `hands` says where every hand is, so that a hand never holds another hand."""

    MEET = (0.44, 0.56)  # while this part of the time goes by, four hands hold him
    FAR_M = 0.60  # no hand goes further out than this

    def child(self, m):
        come, go = smoothstep(part(self.gone(m), 0.18, self.MEET[0])), smoothstep(part(self.gone(m), self.MEET[1], 0.84))
        over = (come + go) / 2
        (here, crown), (there, other) = self._held(self.giver, m, -1), self._held(self.taker, m, 1)
        x, y = lerp(here, there, over)
        return Child(x, y, self.up + 0.05 * math.sin(math.pi * over), turn(crown, other, over), over)

    def gives(self, m):
        return smoothstep(part(self.gone(m), self.MEET[1], 0.80))

    def takes(self, m):
        return smoothstep(part(self.gone(m), 0.06, 0.34))

    def on_palms(self, m, giver):
        """1 while he lies on somebody's open hands, and less while they hold him close, with an arm under his back."""
        if giver:
            return lerp(0.7, 1.0, smoothstep(part(self.gone(m), 0.04, 0.24)))
        return lerp(1.0, 0.36, smoothstep(part(self.gone(m), 0.66, 0.92)))

    def hands(self, m, giver):
        """For the right (1) and the left hand (-1) of one of the two, as he or she sees it: to the right, ahead and up,
        and which way the fingers point, to the right and ahead. The hands of the one who gives are nearer to his middle."""
        right, ahead, (cx, cy) = self.seen_by(self.giver if giver else self.taker, m)
        near = min(1.0, (self.FAR_M - 0.04) / math.hypot(right, ahead))  # who waits for him holds out his hands towards him
        right, ahead = right * near, ahead * near
        nx, ny = -cy, cx  # across him, towards the one who holds him
        if nx * right + ny * ahead > 0:
            nx, ny = -nx, -ny
        up, palms, out = self.child(m).up, self.on_palms(m, giver), {}
        for side in (1, -1):
            head = cx * side > 0
            along = (0.05 if head else -0.10) if giver else (0.13 if head else -0.20)
            open_hand = (right + cx * along + nx * 0.075, ahead + cy * along + ny * 0.075, up - 0.075 + 0.22 * along)
            tight = -0.15 if head else 0.02  # the arm at his head lies along his back, and its hand comes out at his legs
            crook = (right + cx * tight - nx * 0.055, ahead + cy * tight - ny * 0.055, up - 0.120 + 0.22 * tight)
            s = -1 if head else 1
            fingers = lerp((s * cx - 0.35 * nx, s * cy - 0.35 * ny), (-nx, -ny), palms)
            x, y, z = lerp(crook, open_hand, palms)
            short = min(1.0, self.FAR_M / math.hypot(x, y))
            out[side] = (x * short, y * short, z), fingers
        return out


def lying(crown_deg):
    """How far to turn somebody who lies along x with his crown at -x, in radians, to bring it to a direction of the stage."""
    a = math.radians(crown_deg)
    return math.atan2(math.cos(a), math.sin(a)) - math.pi
