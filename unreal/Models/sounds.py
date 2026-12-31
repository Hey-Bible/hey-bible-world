"""Makes the sounds of the app ready, and says where each one is heard.

    <Blender's own python3> unreal/Models/sounds.py

Needs numpy and ffmpeg. Run sound_takes.py, crowd.py and villagers.py first. Writes build/unreal/sound/<name>.wav, which
unreal/Scripts/sound.py imports, and unreal/Content/Explore/sounds.json, which HbwSound.cpp reads.

What people say is cut into syllables and mixed up, because nobody should understand a word: we do not know what they said.
"""
import json
import os
import subprocess
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import moments  # noqa: E402
import villagers  # noqa: E402
from sound_takes import RAW  # noqa: E402

OUT = os.path.dirname(RAW)
RATE = 48000
LOUD = 0.1  # how loud every file is, as the root of the mean square of its louder half. How loud it plays is said below
FADE_S = 2.0  # over which the end of a loop turns into its start

# What goes into each loop.
LOOPS = {'wind': ('wind-b', 'wind-2'), 'birds': ('birds-b', 'birds-2'), 'village': ('village-b', 'village-2'), 'temple': ('temple-b', 'temple-2'),
         'sheep': ('sheep-b', 'sheep-2'), 'night': ('night',), 'fire': ('fire',), 'stable': ('stable',)}
TALKS = {'talk_men': 'talk-men', 'talk_women': 'talk-women', 'talk_mixed': 'talk-mixed', 'talk_one': 'talk-one'}
# In a village street people say something and then pause. Each of these is a few seconds of one take, so mostly of one voice.
TURNS, TURNS_EACH, TURN_S = {'men': 'talk-men', 'women': 'talk-women', 'mixed': 'talk-mixed'}, 5, (2.4, 4.2)
ONCE = {'donkey_1': 'donkey-b', 'donkey_2': 'donkey-2', 'water_1': 'water-b', 'water_2': 'water-2'}
STEPS, STEPS_EACH, STEP_S = {'earth': 'steps-b', 'stone': 'steps-stone'}, 8, 0.36

# Sounds that are all around: how loud, and where. `at` with `full` and `gone` in metres is a region, `high` the metres above ground
# at which it is gone, and `scene` the scene it belongs to. Without a scene it is heard on the land.
TEMPLE_M = 150, 420
BEDS = [
    {'sound': 'wind', 'loud': 0.16}, {'sound': 'birds', 'loud': 0.10, 'high': 60},
    {'sound': 'village', 'loud': 0.09, 'at': [20, -50], 'full': 70, 'gone': 190, 'high': 80},
    {'sound': 'temple', 'loud': 0.30, 'at': 'temple', 'full': TEMPLE_M[0], 'gone': TEMPLE_M[1], 'high': 120},
    {'sound': 'night', 'loud': 0.14, 'scene': 'nativity/shepherds'}, {'sound': 'fire', 'loud': 0.12, 'scene': 'nativity/shepherds'}, {'sound': 'sheep', 'loud': 0.05, 'scene': 'nativity/shepherds'},
    {'sound': 'night', 'loud': 0.07, 'scene': 'nativity/birth'}, {'sound': 'stable', 'loud': 0.14, 'scene': 'nativity/birth'},
    {'sound': 'night', 'loud': 0.12, 'scene': 'nativity/magi'},
    {'sound': 'temple', 'loud': 0.20, 'scene': 'nativity/presentation'}, {'sound': 'wind', 'loud': 0.08, 'scene': 'nativity/presentation'},
]
# Sounds that come from one spot: how loud beside it, full within so many metres, and gone at so many.
TALK, SHEEP = {'loud': 0.34, 'full': 2.0, 'gone': 24}, {'loud': 0.40, 'full': 5, 'gone': 60}
CHAT = {'loud': 0.34, 'full': 2.0, 'gone': 14, 'pause': [1.5, 4.5]}  # in the village: only the group you stand by
WATER, DONKEY = {'loud': 0.40, 'full': 2.0, 'gone': 28, 'pause': [14, 30]}, {'loud': 0.34, 'full': 2.0, 'gone': 26, 'pause': [18, 50]}
MOUTH_M, GROUP_M = 1.45, 3.2  # how high they speak, and how near those are who listen


# ---- The files ----

def read(name):
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', os.path.join(RAW, f'{name}.mp3'), '-ac', '1', '-ar', str(RATE), '-f', 'f32le', '-'],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.float32).astype(float)


def filtered(sound, low=0.0, high=RATE / 2):
    """Only what lies between two pitches, softly cut."""
    waves = np.fft.rfft(sound)
    pitch = np.fft.rfftfreq(len(sound), 1 / RATE)
    keep = 1 / np.sqrt(1 + (pitch / high) ** 8)
    if low:
        keep /= np.sqrt(1 + (low / np.maximum(pitch, 1e-3)) ** 6)
    return np.fft.irfft(waves * keep, len(sound))


def level(sound, window=RATE // 20):
    """How loud a sound is in every twentieth of a second."""
    whole = sound[:len(sound) // window * window].reshape(-1, window)
    return np.sqrt((whole ** 2).mean(1))


def even(sound):
    """As loud as the others, and nowhere too loud."""
    parts = np.sort(level(sound))
    loud = np.sqrt((parts[len(parts) // 2:] ** 2).mean())
    return np.tanh(sound * LOUD / max(loud, 1e-6) / 0.9) * 0.9


def trimmed(sound):
    """Without the silence at both ends."""
    parts = level(sound)
    there = np.flatnonzero(parts > 0.02 * parts.max())
    return sound[there[0] * (RATE // 20):(there[-1] + 1) * (RATE // 20)]


def joined(one, other, long):
    """One sound turning into another over so many samples, as loud in the middle as at the ends."""
    share = np.linspace(0, np.pi / 2, long)
    return np.concatenate([one[:-long], one[-long:] * np.cos(share) + other[:long] * np.sin(share), other[long:]])


def loop(sounds):
    """The sounds one after the other, without an end."""
    long = int(FADE_S * RATE)
    whole = even(trimmed(sounds[0]))
    for sound in sounds[1:]:
        whole = joined(whole, even(trimmed(sound)), long)
    share = np.linspace(0, np.pi / 2, long)
    start = whole[:long] * np.sin(share) + whole[-long:] * np.cos(share)
    return np.concatenate([start, whole[long:-long]])


def mixed_up(sound, rng, part_s=(0.10, 0.20), fade_s=0.02, near=30):
    """Speech without words: cut where it is quiet, shorter than most syllables, and put together in another order.

    A part moves up to `near` places, so what stood in one word ends up seconds apart."""
    fine = RATE // 100
    quiet = np.sqrt((sound[:len(sound) // fine * fine].reshape(-1, fine) ** 2).mean(1))
    cuts, low, high = [0], *(int(s * 100) for s in part_s)
    while cuts[-1] + high < len(quiet):
        cuts.append(cuts[-1] + low + int(quiet[cuts[-1] + low:cuts[-1] + high].argmin()))
    fade, parts = int(fade_s * RATE), [(a * fine, b * fine) for a, b in zip(cuts, cuts[1:])]
    order = np.argsort(np.arange(len(parts)) + rng.uniform(0, near, len(parts)))
    for k in range(len(order) - 2):
        if order[k + 1] == order[k] + 1:  # still beside each other: they could make a word
            order[k + 1], order[k + 2] = order[k + 2], order[k + 1]
    out, end = np.zeros(sum(b - a for a, b in parts) + fade), 0
    up = np.linspace(0, 1, fade)
    for k in order:
        a, b = parts[k]
        piece = np.pad(sound[a:b + fade], (0, max(0, b + fade - len(sound)))).copy()
        piece[:fade] *= up
        piece[-fade:] *= up[::-1]
        out[end:end + len(piece)] += piece
        end += b - a
    return out[:end]


def turns(sound, count, long_s=TURN_S):
    """What somebody says before somebody else does: a take cut where it is quietest, and of its parts the fullest."""
    fine = RATE // 20
    quiet = np.convolve(level(sound, fine), np.ones(5) / 5, 'same')
    cuts, low, high = [0], *(int(s * 20) for s in long_s)
    while cuts[-1] + high < len(quiet):
        cuts.append(cuts[-1] + low + int(quiet[cuts[-1] + low:cuts[-1] + high].argmin()))
    parts = [sound[a * fine:b * fine] for a, b in zip(cuts, cuts[1:])]
    if len(parts) < count:
        raise RuntimeError(f'There are only {len(parts)} turns')
    return sorted(parts, key=lambda part: -np.sqrt((part ** 2).mean()))[:count]


def said(turn, rng, rise_s=0.12, fall_s=0.5):
    """A turn without its words, which comes and goes softly."""
    out = even(filtered(mixed_up(turn, rng), 90, 3400))
    rise, fall = int(rise_s * RATE), int(fall_s * RATE)
    out[:rise] *= np.linspace(0, 1, rise)
    out[-fall:] *= np.linspace(1, 0, fall)
    return out


def footfalls(sound, count):
    """The clearest steps of a walk, each on its own and as loud as the others."""
    sound = filtered(sound, 90, 9000)
    fine, long = RATE // 200, int(STEP_S * RATE)
    parts = level(sound, fine)
    found = []
    rest = parts.copy()
    while len(found) < count:
        k = int(rest.argmax())
        if rest[k] <= 0:
            raise RuntimeError(f'There are only {len(found)} steps')
        rest[max(0, k - 60):k + 60] = 0  # a third of a second: the next one is another step
        start = k * fine - RATE // 40
        if start >= 0 and start + long <= len(sound):
            found.append(sound[start:start + long] * np.minimum(1, np.linspace(0, 30, long)) * np.linspace(1, 0, long) ** 0.7)
    return [np.tanh(step / np.abs(step).max() * 0.8) for step in found]


def write(name, sound):
    with wave.open(os.path.join(OUT, f'{name}.wav'), 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes((np.clip(sound, -0.98, 0.98) * 32767).astype('<i2').tobytes())


def files():
    rng = np.random.default_rng(4)
    for name, takes in LOOPS.items():
        yield name, loop([filtered(read(take), 40) for take in takes])
    for name, take in TALKS.items():
        yield name, loop([filtered(mixed_up(trimmed(read(take)), rng), 90, 3400)])
    for name, take in TURNS.items():
        for k, turn in enumerate(turns(trimmed(read(take)), TURNS_EACH)):
            yield f'turn_{name}_{k + 1}', said(turn, rng)
    for name, take in ONCE.items():
        yield name, even(trimmed(filtered(read(take), 60)))
    for name, take in STEPS.items():
        for k, step in enumerate(footfalls(read(take), STEPS_EACH)):
            yield f'step_{name}_{k + 1}', step


# ---- Where they are heard ----

def spoken(people):
    """A sound for every group that talks, by who is in it: x, y, height above the floor of their crowd, and men, women, mixed or one.

    Several who talk in one group take turns, so they share a sound, in the middle between them."""
    standing = [p for p in people if 'at' in p]
    out, heard = [], []
    for p in standing:
        who, clip = p['model'].split('_')
        if clip != 'talk' or any(p is q for q in heard):
            continue
        x, y, up = p['at']
        group = [q for q in standing if np.hypot(q['at'][0] - x, q['at'][1] - y) < GROUP_M and q['model'].split('_')[1] in ('talk', 'listen')]
        talk = [q for q in group if q['model'].endswith('_talk')]
        heard += talk
        there = {q['model'].split('_')[0] for q in group}
        women = {'woman', 'matron'} & there
        others = there - women - ({'youth'} if len(group) > 4 else set())  # one boy among many women only listens
        kind = 'one' if len(talk) == 1 and len(group) > 4 else 'women' if not others else 'mixed' if women or 'youth' in there else 'men'
        x, y = np.mean([q['at'][:2] for q in talk], axis=0)
        out.append((kind, float(x), float(y), up + MOUTH_M))
    return out


def spots(place, crowd):
    """Every spot of a crowd that sounds. `up` is metres above the land, or above the sea where the crowd has a floor of its own."""
    ax, ay, az = crowd['at']
    base = 0 if crowd['on_land'] else az
    village = place == 'bethlehem'
    out = []
    for kind, x, y, up in spoken(crowd['people']):
        names = [f'turn_{kind}_{k + 1}' for k in range(TURNS_EACH)] if village else [f'talk_{kind}']
        out.append({'sounds': names, 'at': [round(ax + x, 2), round(ay + y, 2)], 'up': round(base + up, 2), 'on_land': crowd['on_land'], **(CHAT if village else TALK)})
    if not village:
        return out
    out.append({'sounds': ['water_1', 'water_2'], 'at': list(villagers.WELL), 'up': 0.8, 'on_land': True, **WATER})
    out += [{'sounds': ['donkey_1', 'donkey_2'], 'at': [x, y], 'up': 1.0, 'on_land': True, **DONKEY} for x, y, _ in villagers.DONKEYS]
    return [*out, {'sounds': ['sheep'], 'at': list(villagers.FLOCK), 'up': 0.7, 'on_land': True, **SHEEP}]


def main():
    os.makedirs(OUT, exist_ok=True)
    for name, sound in files():
        write(name, sound)
        print(f'[sound] {name}: {len(sound) / RATE:.1f} s, {20 * np.log10(np.sqrt((sound ** 2).mean())):.0f} dB')
    heard, middle = [], None
    for place, scene in (('temple', ''), ('bethlehem', ''), ('presentation', 'nativity/presentation')):
        with open(os.path.join(moments.OUT, f'crowd_{place}.json')) as f:
            crowd = json.load(f)
        middle = crowd['at'][:2] if place == 'temple' else middle
        heard += [spot | ({'scene': scene} if scene else {}) for spot in spots(place, crowd)]
    beds = [bed | {'at': middle} if bed.get('at') == 'temple' else bed for bed in BEDS]
    with open(os.path.join(moments.OUT, 'sounds.json'), 'w') as f:
        json.dump({'beds': beds, 'spots': heard, 'steps': {name: [f'step_{name}_{k + 1}' for k in range(STEPS_EACH)] for name in STEPS}}, f)
    print(f'{len(beds)} beds and {len(heard)} spots')


if __name__ == '__main__':
    main()
