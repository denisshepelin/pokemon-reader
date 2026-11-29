import json, sys, os, re, time, hashlib, threading, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
KEY = open(sys.argv[1]).read().strip()
DATA = sys.argv[2]; OUT = sys.argv[3]; LIMIT = int(sys.argv[4]) if len(sys.argv) > 4 else 0
VOICE = os.environ.get('VOICE', 'Grace')
os.makedirs(OUT, exist_ok=True)
SPEED = {'s': 0.8, 'w': 0.85, 'd': 0.9}
LANGS = [('en', 1), ('ru', 2), ('de', 3), ('fr', 4)]
def clean(t): return t.replace('♀', '').replace('♂', '').replace('’', "'").strip()
def sentences(d): return re.split(r'(?<=[.!?])\s+', d)
d = json.load(open(DATA))
clips = {}
for p in d:
    for lang, i in LANGS:
        clips[f'{lang}|w|{p[i].replace("-", "")}'] = 1
        for word in p[i].split(' '):
            for s in word.split('-'): clips[f'{lang}|s|{s}'] = 1
    for s in sentences(p[6]): clips[f'ru|d|{s}'] = 1
keys = list(clips)
if LIMIT: keys = keys[:LIMIT]
fname = lambda k: hashlib.sha1((VOICE + '|' + k).encode()).hexdigest()[:16] + '.mp3'
json.dump({k: fname(k) for k in keys}, open(os.path.join(OUT, 'index.json'), 'w'), ensure_ascii=False)
lock = threading.Lock(); stamps = []
def throttle():
    while True:
        with lock:
            now = time.time()
            while stamps and now - stamps[0] > 60: stamps.pop(0)
            if len(stamps) < 90: stamps.append(now); return
        time.sleep(0.5)
def gen(k):
    path = os.path.join(OUT, fname(k))
    if os.path.exists(path) and os.path.getsize(path) > 0: return 'cached'
    lang, kind, text = k.split('|', 2)
    body = json.dumps({'model': 'tts-rt-v2', 'language': lang, 'voice': VOICE, 'audio_format': 'mp3',
                       'sample_rate': 24000, 'bitrate': 32000, 'speed': SPEED[kind], 'reduce_silence': True,
                       'text': clean(text)}).encode()
    for attempt in range(6):
        throttle()
        req = urllib.request.Request('https://tts-rt.soniox.com/tts', data=body, method='POST',
              headers={'Content-Type': 'application/json', 'Authorization': 'Bearer ' + KEY, 'User-Agent': 'curl/8.5.0', 'Accept': '*/*'})
        try:
            with urllib.request.urlopen(req, timeout=60) as r: audio = r.read()
            if len(audio) < 200: raise RuntimeError('tiny audio')
            open(path + '.tmp', 'wb').write(audio); os.replace(path + '.tmp', path); return 'ok'
        except urllib.error.HTTPError as e:
            msg = e.read()[:300]
            if e.code in (429, 500, 503, 408): time.sleep(2 ** attempt); continue
            return f'ERR {e.code} {k} {msg}'
        except Exception as e:
            time.sleep(2 ** attempt); err = str(e)
    return f'ERR retries {k} {err if "err" in dir() else ""}'
print('clips', len(keys), flush=True)
done = 0
with ThreadPoolExecutor(3) as ex:
    for res in ex.map(gen, keys):
        done += 1
        if res.startswith('ERR'): print(res, flush=True)
        if done % 100 == 0: print('done', done, flush=True)
print('finished', done, flush=True)
