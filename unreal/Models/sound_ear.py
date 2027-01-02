"""Lets models that can hear say how a sound comes across, because whoever builds this may not be able to listen.

    VENICE_API_KEY=... python3 unreal/Models/sound_ear.py <sound or film> ...

Each model hears the first half minute without being told what it is, and says how natural and how eerie it is, from 0 to 10. A few cents
for twenty sounds. They do not always agree, so look for what several of them say. People decide in the end.
"""
import base64
import http.client
import json
import os
import re
import subprocess
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

API = 'https://api.venice.ai/api/v1/chat/completions'
EARS = 'gemini-3-1-pro-preview', 'gemini-3-8-flash', 'gemini-4-hydrogen'
LONG_S, AT_ONCE = 30, 6
SILENT_DB = -70  # given silence, the models make up what they hear
ASK = '''Listen to this recording. It may be used as background sound in a calm daytime scene with people outdoors. Judge only what you hear.
Answer with JSON only: {"hear": "<at most 25 words>", "natural": <0-10, 10 = a real unedited field recording>, "eerie": <0-10, 10 = demonic or horror-like, 0 = not at all>, "why": "<at most 25 words>", "words": "<words you clearly understand and the language, or none>"}'''


def answer_in(text):
    """The JSON in what a model said, which it may have wrapped in other words, or None if there is none."""
    start, end = text.find('{'), text.rfind('}')
    if start < 0 or end < start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except json.JSONDecodeError:
        return None


def loudest(path):
    """The loudest moment of the part that is heard, in decibels. Full loudness is 0."""
    said = subprocess.run(['ffmpeg', '-i', path, '-t', str(LONG_S), '-vn', '-af', 'volumedetect', '-f', 'null', '-'], check=True, capture_output=True, text=True).stderr
    found = re.search(r'max_volume: (-?[\d.]+|-inf) dB', said)
    if not found:
        raise ValueError(f'{path} has no sound')
    return float(found[1])


def heard(path, ear, key):
    sound = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-t', str(LONG_S), '-vn', '-ac', '1', '-b:a', '128k', '-f', 'mp3', '-'], check=True, capture_output=True).stdout
    parts = [{'type': 'text', 'text': ASK}, {'type': 'input_audio', 'input_audio': {'data': base64.b64encode(sound).decode(), 'format': 'mp3'}}]
    body = {'model': ear, 'max_tokens': 3000, 'temperature': 0.2, 'messages': [{'role': 'user', 'content': parts}]}
    headers = {'Content-Type': 'application/json', 'User-Agent': 'curl/8', 'Authorization': f'Bearer {key}'}
    with urllib.request.urlopen(urllib.request.Request(API, json.dumps(body).encode(), headers), timeout=100) as reply:
        return answer_in(json.load(reply)['choices'][0]['message']['content'] or '')


def line(path, ear, key):
    """What to print about one sound and one model. Whatever goes wrong is said here, so that the other answers still come."""
    try:
        said = heard(path, ear, key)
    except (OSError, ValueError, LookupError, TypeError, http.client.HTTPException, subprocess.CalledProcessError) as e:
        return f'failed: {type(e).__name__}: {e}'
    if said is None:
        return 'gave no answer'
    eerie, natural, hear, why, words = (said.get(name, '?') for name in ('eerie', 'natural', 'hear', 'why', 'words'))
    return f'eerie {eerie}, natural {natural} | {hear} | {why} | words: {words}'


def main():
    key = os.environ['VENICE_API_KEY']
    for path in sys.argv[1:]:
        if loudest(path) < SILENT_DB:
            sys.exit(f'{path} is silent')
    jobs = [(path, ear) for path in sys.argv[1:] for ear in EARS]
    with ThreadPoolExecutor(AT_ONCE) as pool:
        for (path, ear), said in zip(jobs, pool.map(lambda job: line(*job, key), jobs)):
            print(f'{os.path.basename(path)} | {ear} | {said}', flush=True)


if __name__ == '__main__':
    main()
