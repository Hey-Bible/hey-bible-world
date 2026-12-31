"""Makes the raw sounds of the app with Sonilo's sound model on Venice, for about two dollars in all.

    VENICE_API_KEY=... python3 unreal/Models/sound_takes.py [wind-2 ...]

Writes build/unreal/sound/raw/<name>.mp3 and leaves alone what is there. No two runs sound the same, so keep the files. Listen to
a new take, or look at its spectrogram: some are nearly silent. sounds.py makes them ready for the app.
"""
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'build', 'unreal', 'sound', 'raw')
API, MODEL = 'https://api.venice.ai/api/v1/audio/', 'sonilo-v1-1-sound-effects'
TRIES, PAUSE_S = 40, 3
PLAIN = ' No music, no traffic, no machines, nothing modern.'
TALK = ' Low and mumbled, no words can be understood, no laughter, no other sounds, dry outdoor field recording.' + PLAIN
WIND = 'Soft steady wind over a dry hillside, moving through olive leaves and dry grass, open countryside, field recording.' + PLAIN
BIRDS = 'A few small birds chirping far apart in olive trees on a quiet warm late afternoon in dry hills, field recording.' + PLAIN
VILLAGE = 'Distant murmur of a small group of villagers talking calmly outdoors among stone houses, men and women, words cannot be understood, no laughter, field recording.' + PLAIN
TEMPLE = 'Low murmur of a large crowd in a huge open stone courtyard, soft echo from stone walls, bare feet on paving, words cannot be understood, calm and solemn.' + PLAIN
SHEEP = 'A small flock of sheep grazing on a hillside, now and then one bleats, a lamb answers far away, tearing of grass, no bells.' + PLAIN
# How many seconds of what.
TAKES = {
    'wind-b': (20, WIND), 'wind-2': (60, WIND), 'birds-b': (20, BIRDS), 'birds-2': (60, BIRDS), 'village-b': (20, VILLAGE), 'village-2': (45, VILLAGE),
    'temple-b': (20, TEMPLE), 'temple-2': (60, TEMPLE), 'sheep-b': (15, SHEEP), 'sheep-2': (30, SHEEP),
    'talk-men': (25, 'Two older men talking quietly with each other, taking turns, a few metres away.' + TALK),
    'talk-women': (25, 'Two women talking quietly with each other, taking turns, a few metres away.' + TALK),
    'talk-mixed': (25, 'A man, a woman and a boy talking quietly with each other, taking turns, a few metres away.' + TALK),
    'talk-one': (25, 'One old man speaking calmly and slowly to a few listeners, with pauses, a few metres away.' + TALK),
    'steps-b': (10, 'One person walking barefoot at a calm pace on dry packed earth with a little gravel, close, soft footfalls, long robe brushing.' + PLAIN),
    'steps-stone': (20, 'One person walking barefoot at a calm even pace on smooth stone paving, close, soft separate slapping footfalls, slight open echo, no wind.' + PLAIN),
    'donkey-b': (6, 'A donkey snorts, shifts its hooves on dry earth and shakes its ears, outdoors, close.' + PLAIN),
    'donkey-2': (8, 'A donkey breathes out through its nose, shifts its hooves on dry earth, outdoors, close.' + PLAIN),
    'water-b': (10, 'Water poured from a leather bucket into a clay jar beside a stone well, hollow gurgle rising in pitch, outdoors, close.' + PLAIN),
    'water-2': (10, 'Water poured slowly from a leather bucket into a clay jar beside a stone well, hollow gurgle rising in pitch, outdoors, close.' + PLAIN),
    'night': (60, 'Quiet night on dry open hills, a few crickets, very soft wind, wide and calm, field recording.' + PLAIN),
    'fire': (30, 'A small campfire of dry branches burning quietly outdoors, soft crackling, close.' + PLAIN),
    'stable': (45, 'Inside a small cave stable at night, an ox breathes slowly, straw rustles now and then, very quiet and close.' + PLAIN),
}


def post(what, body):
    headers = {'Content-Type': 'application/json', 'User-Agent': 'curl/8', 'Authorization': f'Bearer {os.environ["VENICE_API_KEY"]}'}
    with urllib.request.urlopen(urllib.request.Request(API + what, json.dumps(body).encode(), headers), timeout=60) as answer:
        return answer.headers.get('Content-Type', ''), answer.read()


def make(name):
    path = os.path.join(RAW, f'{name}.mp3')
    if os.path.exists(path):
        return
    seconds, prompt = TAKES[name]
    job = json.loads(post('queue', {'model': MODEL, 'prompt': prompt, 'duration_seconds': seconds})[1])
    for _ in range(TRIES):
        kind, data = post('retrieve', {'model': MODEL, 'queue_id': job['queue_id'], 'delete_media_on_completion': True})
        if not kind.startswith('application/json'):
            with open(path, 'wb') as f:
                f.write(data)
            print(f'[sound] {name}', flush=True)
            return
        time.sleep(PAUSE_S)
    raise RuntimeError(f'{name} did not come. The job is {job["queue_id"]}')


def main():
    names = sys.argv[1:] or list(TAKES)
    unknown = set(names) - set(TAKES)
    if unknown:
        raise SystemExit(f'Unknown: {", ".join(sorted(unknown))}. Choose from {", ".join(TAKES)}.')
    os.makedirs(RAW, exist_ok=True)
    with ThreadPoolExecutor(6) as pool:
        list(pool.map(make, names))


if __name__ == '__main__':
    main()
