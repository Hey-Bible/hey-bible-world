"""Makes the sounds of the app ready, and says where each one is heard.

    <Blender's own python3> unreal/Models/sounds.py

Needs numpy and ffmpeg. Run sound_takes.py, crowd.py and villagers.py first. Writes build/unreal/sound/<name>.wav, which
unreal/Scripts/sound.py imports, and unreal/Content/Explore/sounds.json, which HbwSound.cpp reads.

Nobody should understand a word, because we do not know what they said. So every group sounds like several people who chat a few
metres away, and no voice is ever heard alone. Speech that was cut up and mixed sounded like demons.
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
LOOPS = {'wind': ('wind-b', 'wind-2'), 'birds': ('birds-b', 'birds-2'), 'village': ('court-son', 'lane-3'), 'temple': ('court-2', 'court-son'),
         'sheep': ('sheep-b', 'sheep-2'), 'night': ('night',), 'fire': ('fire',), 'stable': ('stable-2',)}
CALMED, OVER = ('court-2', 'court-son'), 1.8  # the takes of the crowd of the temple, where somebody shouts; and how far above the usual loudness one voice may come
# A group says something and then pauses. Each of these is a few seconds of one take. Small groups with men in them came out as growls,
# so all but the women are cut from the crowd of the temple.
TURNS, TURNS_EACH, TURN_S = {'women': 'chat-women', 'mixed': 'court-2'}, 3, (3.0, 5.0)
ONCE = {'donkey_1': 'donkey-4', 'water_1': 'water-b', 'water_2': 'water-2'}
STEPS, STEPS_EACH, STEP_S = {'earth': 'steps-b', 'stone': 'steps-stone'}, 8, 0.36

# Sounds that are all around: how loud, and where. `at` with `full` and `gone` in metres is a region, `high` the metres above ground
# at which it is gone, and `scene` the scene it belongs to. Without a scene it is heard on the land.
TEMPLE_M = 150, 420
BEDS = [
    {'sound': 'wind', 'loud': 0.16}, {'sound': 'birds', 'loud': 0.10, 'high': 60},
    {'sound': 'village', 'loud': 0.09, 'at': [20, -50], 'full': 70, 'gone': 190, 'high': 80},
    {'sound': 'temple', 'loud': 0.30, 'at': 'temple', 'full': TEMPLE_M[0], 'gone': TEMPLE_M[1], 'high': 120},
    {'sound': 'night', 'loud': 0.14, 'scene': 'nativity/shepherds'}, {'sound': 'fire', 'loud': 0.12, 'scene': 'nativity/shepherds'}, {'sound': 'sheep', 'loud': 0.05, 'scene': 'nativity/shepherds'},
    {'sound': 'night', 'loud': 0.07, 'scene': 'nativity/birth'}, {'sound': 'stable', 'loud': 0.10, 'scene': 'nativity/birth'},
    {'sound': 'night', 'loud': 0.12, 'scene': 'nativity/magi'},
    {'sound': 'temple', 'loud': 0.20, 'scene': 'nativity/presentation'}, {'sound': 'wind', 'loud': 0.08, 'scene': 'nativity/presentation'},
    {'sound': 'fire', 'loud': 0.14, 'scene': 'nativity/incense'}, {'sound': 'wind', 'loud': 0.07, 'scene': 'nativity/incense'},  # lamps and coals, and the day outside
    {'sound': 'wind', 'loud': 0.12, 'scene': 'nativity/annunciation'}, {'sound': 'birds', 'loud': 0.10, 'scene': 'nativity/annunciation'},
    {'sound': 'wind', 'loud': 0.14, 'scene': 'nativity/visitation'}, {'sound': 'birds', 'loud': 0.11, 'scene': 'nativity/visitation'},
    {'sound': 'wind', 'loud': 0.12, 'scene': 'nativity/naming'}, {'sound': 'birds', 'loud': 0.11, 'scene': 'nativity/naming'},
    {'sound': 'temple', 'loud': 0.16, 'scene': 'childhood/teachers'}, {'sound': 'wind', 'loud': 0.08, 'scene': 'childhood/teachers'},
]
# Sounds that come from one spot: how loud beside it, full within so many metres, and gone at so many.
CHAT = {'loud': 0.24, 'full': 2.0, 'gone': 14, 'pause': [2.0, 6.0]}  # only the group you stand by
SHEEP = {'loud': 0.40, 'full': 5, 'gone': 60}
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


def calm(sound, over=OVER):
    """Turns down whoever shouts, so that no voice stands out from the others. The rest stays as it is."""
    window = RATE // 20
    parts = level(sound, window)
    turned = np.minimum(1, over * np.median(parts) / np.maximum(parts, 1e-9))
    padded = np.pad(turned, 2, 'edge')
    lowest = np.lib.stride_tricks.sliding_window_view(padded, 5).min(1)  # it goes down a tenth of a second before the shout
    soft = np.convolve(np.pad(lowest, 1, 'edge'), np.ones(3) / 3, 'valid')
    return sound * np.interp(np.arange(len(sound)), (np.arange(len(soft)) + 0.5) * window, soft)


def trimmed(sound):
    """Without the silence at both ends."""
    parts = level(sound)
    there = np.flatnonzero(parts > 0.02 * parts.max())
    return sound[there[0] * (RATE // 20):(there[-1] + 1) * (RATE // 20)]


def take(name, low=0.0):
    """A recording without what lies below a pitch, and without shouts where somebody shouts in it."""
    sound = filtered(read(name), low) if low else read(name)
    return calm(trimmed(sound)) if name in CALMED else sound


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


def said(turn, rise_s=0.6, fall_s=0.9):
    """A turn that comes and goes softly."""
    out = even(filtered(turn, 90, 6000))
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


def clear(made):
    """Takes away the sounds of earlier runs, or sound.py would put them in the app. The takes are in a folder of their own."""
    for file in sorted(os.listdir(OUT)):
        if file.endswith('.wav') and file[:-4] not in made:
            os.remove(os.path.join(OUT, file))
            print(f'[sound] {file} is gone')


def files():
    for name, takes in LOOPS.items():
        yield name, loop([take(each, 40) for each in takes])
    for name, each in TURNS.items():
        for k, turn in enumerate(turns(trimmed(take(each)), TURNS_EACH)):
            yield f'turn_{name}_{k + 1}', said(turn)
    for name, each in ONCE.items():
        yield name, even(trimmed(take(each, 60)))
    for name, each in STEPS.items():
        for k, step in enumerate(footfalls(take(each), STEPS_EACH)):
            yield f'step_{name}_{k + 1}', step


# ---- Where they are heard ----

def spoken(people):
    """A sound for every group that talks, by who is in it: women or mixed, and x, y and the height above the floor of their crowd.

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
        kind = 'women' if not others else 'mixed'
        x, y = np.mean([q['at'][:2] for q in talk], axis=0)
        out.append((kind, float(x), float(y), up + MOUTH_M))
    return out


def spots(place, crowd):
    """Every spot of a crowd that sounds. `up` is metres above the land, or above the sea where the crowd has a floor of its own."""
    ax, ay, az = crowd['at']
    base = 0 if crowd['on_land'] else az
    out = []
    for kind, x, y, up in spoken(crowd['people']):
        out.append({'sounds': [f'turn_{kind}_{k + 1}' for k in range(TURNS_EACH)], 'at': [round(ax + x, 2), round(ay + y, 2)], 'up': round(base + up, 2), 'on_land': crowd['on_land'], **CHAT})
    if place != 'bethlehem':
        return out
    out.append({'sounds': ['water_1', 'water_2'], 'at': list(villagers.WELL), 'up': 0.8, 'on_land': True, **WATER})
    out += [{'sounds': ['donkey_1'], 'at': [x, y], 'up': 1.0, 'on_land': True, **DONKEY} for x, y, _ in villagers.DONKEYS]
    return [*out, {'sounds': ['sheep'], 'at': list(villagers.FLOCK), 'up': 0.7, 'on_land': True, **SHEEP}]


def main():
    os.makedirs(OUT, exist_ok=True)
    made = set()
    for name, sound in files():
        write(name, sound)
        made.add(name)
        print(f'[sound] {name}: {len(sound) / RATE:.1f} s, {20 * np.log10(np.sqrt((sound ** 2).mean())):.0f} dB')
    clear(made)
    heard, middle = [], None
    for place, scene in (('temple', ''), ('bethlehem', ''), ('presentation', 'nativity/presentation'), ('teachers', 'childhood/teachers')):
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
