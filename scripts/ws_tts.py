# Soniox realtime TTS over WebSocket with character timestamps.
# usage: ws_tts.py KEYFILE JOBS.json OUTDIR   (JOBS: [{"id":..., "lang":..., "text":..., "speed":...}])
import asyncio, json, sys, os, base64, uuid, time
import websockets

KEY = open(sys.argv[1]).read().strip()
JOBS = json.load(open(sys.argv[2], encoding='utf-8'))
OUT = sys.argv[3]
VOICE = os.environ.get('VOICE', 'Grace')
CONC = int(os.environ.get('CONC', '3'))
os.makedirs(OUT, exist_ok=True)
URL = 'wss://tts-rt.soniox.com/tts-websocket'

async def one(job):
    mp3 = os.path.join(OUT, job['id'] + '.mp3'); meta = os.path.join(OUT, job['id'] + '.json')
    if os.path.exists(mp3) and os.path.exists(meta): return 'cached'
    sid = 's-' + uuid.uuid4().hex[:12]
    cfg = {'model': 'tts-rt-v2', 'language': job['lang'], 'voice': VOICE, 'audio_format': 'mp3',
           'sample_rate': 24000, 'bitrate': 32000, 'speed': job.get('speed', 0.85),
           'stream_id': sid, 'return_timestamps': True}
    if job.get('reduce_silence') is not None: cfg['reduce_silence'] = job['reduce_silence']
    for attempt in range(6):
        try:
            async with websockets.connect(URL, additional_headers={'Authorization': 'Bearer ' + KEY},
                                          user_agent_header='curl/8.5.0', open_timeout=30) as ws:
                await ws.send(json.dumps(cfg))
                await ws.send(json.dumps({'text': job['text'], 'text_end': True, 'stream_id': sid}))
                audio = bytearray(); chars, st, en = [], [], []
                while True:
                    msg = json.loads(await asyncio.wait_for(ws.recv(), 60))
                    if msg.get('error_code') or msg.get('error_message'):
                        raise RuntimeError(json.dumps(msg)[:300])
                    if msg.get('audio'): audio += base64.b64decode(msg['audio'])
                    ts = msg.get('timestamps')
                    if ts:
                        chars += ts['characters']; st += ts['character_start_times_seconds']; en += ts['character_end_times_seconds']
                    if msg.get('terminated'): break
            if len(audio) < 200: raise RuntimeError('tiny audio')
            open(mp3, 'wb').write(audio)
            json.dump({'text': job['text'], 'chars': chars, 'start': st, 'end': en}, open(meta, 'w'), ensure_ascii=False)
            return 'ok'
        except Exception as e:
            err = str(e)
            if 'invalid' in err.lower() and 'request' in err.lower(): return 'ERR ' + job['id'] + ' ' + err
            await asyncio.sleep(2 ** attempt)
    return 'ERR ' + job['id'] + ' ' + err

async def main():
    sem = asyncio.Semaphore(CONC); done = 0; stamps = []
    async def run(j):
        nonlocal done
        async with sem:
            while True:  # ~90 streams/minute
                now = time.time(); stamps[:] = [s for s in stamps if now - s < 60]
                if len(stamps) < 90: stamps.append(now); break
                await asyncio.sleep(0.5)
            r = await one(j)
        done += 1
        if r.startswith('ERR'): print(r, flush=True)
        if done % 50 == 0: print('done', done, flush=True)
    print('jobs', len(JOBS), flush=True)
    await asyncio.gather(*(run(j) for j in JOBS))
    print('finished', done, flush=True)

asyncio.run(main())
