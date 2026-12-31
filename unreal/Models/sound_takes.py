"""Makes the raw sounds of the app with sound models on Venice, nearly all with Sonilo's, for about two dollars in all.

    VENICE_API_KEY=... python3 unreal/Models/sound_takes.py [wind-2 ...]

Writes build/unreal/sound/raw/<name>.mp3 and leaves alone what is there. No two runs sound the same, so keep the files. Listen to
a new take, or let sound_ear.py do it: some are nearly silent, and some are eerie. Never ask for one voice, or for
low or mumbled ones: the model made growls. Several friendly people at once sound real. sounds.py makes them ready for the app.
"""
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'build', 'unreal', 'sound', 'raw')
API, MODEL = 'https://api.venice.ai/api/v1/audio/', 'sonilo-v1-1-sound-effects'
OTHER_MODELS = {'chat-women': 'mmaudio-v2-text-to-audio'}  # Sonilo's women sounded garbled
TRIES, PAUSE_S = 40, 8
PLAIN = ' No music, no traffic, no machines, nothing modern.'
WIND = 'Soft steady wind over a dry hillside, moving through olive leaves and dry grass, open countryside, field recording.' + PLAIN
BIRDS = 'A few small birds chirping far apart in olive trees on a quiet warm late afternoon in dry hills, field recording.' + PLAIN
VILLAGE = ('Pleasant small village lane on a sunny afternoon, a few men, women and children chatting in a friendly way some distance away at normal '
           'speaking pitch, sparrows, real field recording, open air, no echo.' + PLAIN)
TEMPLE = ('Relaxed daytime crowd in a wide open sunny town square, many men, women and children chatting in a friendly way at normal speaking pitch, '
          'some footsteps, a child laughs far off, sparrows, natural field recording, open air, no echo.' + PLAIN)
SHEEP = 'A small flock of sheep grazing on a hillside, now and then one bleats, a lamb answers far away, tearing of grass, no bells.' + PLAIN
CHAT = (' chatting together in a relaxed friendly way on a sunny day in an open square, several voices at once at normal speaking pitch, some metres '
        'away, no single voice stands out, natural field recording, open air, no echo.' + PLAIN)
# How many seconds of what.
TAKES = {
    'wind-b': (20, WIND), 'wind-2': (60, WIND), 'birds-b': (20, BIRDS), 'birds-2': (60, BIRDS), 'lane-3': (60, VILLAGE),
    'court-2': (60, TEMPLE), 'court-son': (20, TEMPLE), 'sheep-b': (15, SHEEP), 'sheep-2': (30, SHEEP),
    'chat-women': (20, 'Two young women chatting cheerfully with each other outdoors, natural bright conversational voices at normal pitch, a few metres away, foreign language, real field recording.' + PLAIN),
    'chat-mixed': (40, 'A small group of men and women' + CHAT),
    'steps-b': (10, 'One person walking barefoot at a calm pace on dry packed earth with a little gravel, close, soft footfalls, long robe brushing.' + PLAIN),
    'steps-stone': (20, 'One person walking barefoot at a calm even pace on smooth stone paving, close, soft separate slapping footfalls, slight open echo, no wind.' + PLAIN),
    'donkey-4': (8, 'Two slow hoof steps of a donkey on dry earth, then it chews dry straw peacefully, soft, outdoors.' + PLAIN),
    'water-b': (10, 'Water poured from a leather bucket into a clay jar beside a stone well, hollow gurgle rising in pitch, outdoors, close.' + PLAIN),
    'water-2': (10, 'Water poured slowly from a leather bucket into a clay jar beside a stone well, hollow gurgle rising in pitch, outdoors, close.' + PLAIN),
    'night': (60, 'Quiet night on dry open hills, a few crickets, very soft wind, wide and calm, field recording.' + PLAIN),
    'fire': (30, 'A small campfire of dry branches burning quietly outdoors, soft crackling, close.' + PLAIN),
    'stable-2': (45, 'Peaceful barn at night, cows quietly chewing hay, straw rustles now and then, cosy and soft, a little way off, real field recording.' + PLAIN),
}

def post(what, body):
    headers = {'Content-Type': 'application/json', 'User-Agent': 'curl/8', 'Authorization': f'Bearer {os.environ["VENICE_API_KEY"]}'}
    with urllib.request.urlopen(urllib.request.Request(API + what, json.dumps(body).encode(), headers), timeout=60) as answer:
        return answer.headers.get('Content-Type', ''), answer.read()


def make(name):
    path = os.path.join(RAW, f'{name}.mp3')
    if os.path.exists(path):
        return
    model, (seconds, prompt) = OTHER_MODELS.get(name, MODEL), TAKES[name]
    job = json.loads(post('queue', {'model': model, 'prompt': prompt, 'duration_seconds': seconds})[1])
    for _ in range(TRIES):
        kind, data = post('retrieve', {'model': model, 'queue_id': job['queue_id'], 'delete_media_on_completion': True})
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
