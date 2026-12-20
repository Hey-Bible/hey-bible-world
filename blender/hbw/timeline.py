"""Which frame shows what: shots, camera moves and cues as a function of time. No bpy."""

import math
from dataclasses import dataclass


def smoothstep(t):
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def lerp(a, b, t):
    if isinstance(a, (list, tuple)):
        return tuple(lerp(p, q, t) for p, q in zip(a, b))
    return a + (b - a) * t


@dataclass(frozen=True)
class Frame:
    """Everything that changes from one frame to the next."""

    shot: str
    number: int  # in the clip, from 1
    time: float  # seconds into the clip, for flicker and breathing
    camera_at: tuple
    look_at: tuple
    lens_mm: float
    glory: float
    host: float
    awe: float
    shows: tuple = ()  # what the shot is framed on


def select(scene, ids=()):
    return [s for s in scene["shots"] if not ids or s["id"] in ids]


def frame_count(shot, fps):
    return max(1, round(shot["seconds"] * fps))


def state(shot, seconds, clip_seconds, number=0):
    """The state `seconds` into a shot."""
    t = min(max(seconds / shot["seconds"], 0.0), 1.0)
    start = shot["camera"]["from"]
    end = shot["camera"].get("to", start)
    move = smoothstep(t)
    # The light arrives early in its shot, so that people have time to react to it.
    cue = lambda name, begin, finish: lerp(*shot["cues"][name], smoothstep((t - begin) / (finish - begin)))  # noqa: E731
    return Frame(
        shot=shot["id"],
        number=number,
        time=clip_seconds,
        camera_at=lerp(start["at"], end["at"], move),
        look_at=lerp(start["look_at"], end["look_at"], move),
        lens_mm=lerp(start["lens_mm"], end["lens_mm"], move),
        glory=cue("glory", 0.12, 0.5),
        host=cue("host", 0.05, 0.85),
        awe=cue("awe", 0.3, 0.6),
        shows=tuple(shot["shows"]),
    )


def clip_frames(scene, ids=()):
    """Every frame of the clip, in order."""
    fps = scene["render"]["fps"]
    frames, elapsed, number = [], 0.0, 0
    for shot in select(scene, ids):
        for i in range(frame_count(shot, fps)):
            number += 1
            frames.append(state(shot, i / fps, elapsed + i / fps, number))
        elapsed += frame_count(shot, fps) / fps
    return frames


def key_frames(scene, ids=()):
    """One still per shot, as (file name, state). Names keep the shot's place in the whole scene."""
    out, elapsed = [], 0.0
    for index, shot in enumerate(scene["shots"], 1):
        if not ids or shot["id"] in ids:
            out.append((f"{index}-{shot['id']}.png", state(shot, shot["key_frame_at"], elapsed + shot["key_frame_at"])))
        elapsed += frame_count(shot, scene["render"]["fps"]) / scene["render"]["fps"]
    return out


def flicker(t):
    """Firelight, from about 0.8 to 1.2, the same every run."""
    return 1 + 0.1 * math.sin(t * 11.3) + 0.06 * math.sin(t * 23.7 + 1) + 0.04 * math.sin(t * 5.1 + 2)


def bearing(a, b):
    """Degrees clockwise from forward (+y), from point a to point b."""
    return math.degrees(math.atan2(b[0] - a[0], b[1] - a[1]))


def turn(start_deg, end_deg, t):
    """Turns the short way round."""
    return start_deg + ((end_deg - start_deg + 180) % 360 - 180) * t
