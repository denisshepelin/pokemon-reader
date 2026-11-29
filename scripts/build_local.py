import json, base64, os, sys
S = sys.argv[1]  # scratchpad dir
OUT = sys.argv[2]
t = open(f'{S}/template.html', encoding='utf-8').read()

def rep(a, b, count=1):
    global t
    n = t.count(a)
    assert n == count, (n, a)
    t = t.replace(a, b)

# document skeleton (local file, not an artifact)
rep('<title>Читаем с покемонами</title>\n<meta name="claude:viewport-fit-sides" content="cover">',
    '<!doctype html>\n<html lang="ru">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n<title>Читаем с покемонами</title>')
rep('</style>\n', '</style>\n</head>\n<body>\n')
t = t.rstrip() + '\n</body>\n</html>\n'

# embedded images
rep('const DATA = /*DATA*/;', 'const DATA = /*DATA*/;\nconst IMG = /*IMG*/;\nconst AUD = /*AUD*/;')
rep('src="img/${id}.webp"', 'src="${IMG[id]}"')
rep('src="img/${p[0]}.webp"', 'src="${IMG[p[0]]}"')
rep('im.src = `img/${q[0]}.webp`;', 'im.src = IMG[q[0]];')

# Soniox clips via Web Audio, browser speech only as fallback
rep("const say = (text, code, rate) => new Promise(res => {\n  if (!synth) return res();",
    """let actx = null, src = null;
const bufs = new Map();
const ctx = () => { if (!actx) { const C = window.AudioContext || window.webkitAudioContext; actx = C ? new C() : null; } if (actx && actx.state === 'suspended') actx.resume(); return actx; };
const b64 = s => { const bin = atob(s); const a = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) a[i] = bin.charCodeAt(i); return a.buffer; };
const getBuf = async key => {
  if (bufs.has(key)) return bufs.get(key);
  const c = ctx(); if (!c) return null;
  const p = new Promise((ok, bad) => c.decodeAudioData(b64(AUD[key]), ok, bad));
  bufs.set(key, p); return p;
};
const playClip = (key, id) => getBuf(key).then(buf => new Promise(res => {
  if (!buf || id !== runId) return res();
  const s = actx.createBufferSource(); s.buffer = buf; s.connect(actx.destination);
  let done = false; const fin = () => { if (done) return; done = true; if (src === s) src = null; res(); };
  s.onended = fin; setTimeout(fin, buf.duration * 1000 + 400);
  src = s; s.start();
})).catch(() => {});
const say = (text, code, rate, kind = 's') => {
  const key = code.slice(0, 2) + '|' + kind + '|' + text;
  if (AUD[key]) return playClip(key, runId);
  return sayTTS(text, code, rate);
};
const sayTTS = (text, code, rate) => new Promise(res => {
  if (!synth) return res();""")
rep("const stop = () => { runId++; if (synth) synth.cancel(); clearHl(); };",
    "const stop = () => { runId++; if (synth) synth.cancel(); if (src) { try { src.stop(); } catch (e) {} src = null; } ctx(); clearHl(); };")
rep("await say(nameOf(DATA[cur-1], L.k), L.voice, .8);", "await say(nameOf(DATA[cur-1], L.k), L.voice, .8, 'w');")
rep("say(nameOf(DATA[cur-1], L.k), L.voice, .8).then(", "say(nameOf(DATA[cur-1], L.k), L.voice, .8, 'w').then(")
rep("await say(s.textContent, 'ru-RU', .85);", "await say(s.textContent, 'ru-RU', .85, 'd');")
rep("await wait(280);", "await wait(350);")
# the voice warning is irrelevant now: clips are embedded
rep("const missing = LANGS.filter(l => shown.includes(l.k) && synth && voices.length && !pickVoice(l.voice)).map(l => l.name);", "")
rep("""${!synth ? '<p class="warn">Этот браузер не умеет говорить вслух. Попробуйте Chrome или Safari.</p>' : missing.length ? `<p class="warn">На этом устройстве нет голоса для: ${missing.join(', ')}. Его можно добавить в настройках речи системы.</p>` : ''}""", "")
rep("if (synth) synth.onvoiceschanged = () => { loadVoices(); if (location.hash !== '#all') render(); };",
    "if (synth) synth.onvoiceschanged = loadVoices;")


rep('const AUD = /*AUD*/;', 'const AUD = /*AUD*/;\nconst SPELL = /*SPELL*/;')
rep("const playClip = (key, id) => getBuf(key).then(buf => new Promise(res => {",
    "const playClip = (key, id, off, dur) => getBuf(key).then(buf => new Promise(res => {")
rep("s.onended = fin; setTimeout(fin, buf.duration * 1000 + 400);\n  src = s; s.start();",
    "const d = dur != null ? dur : buf.duration - (off || 0);\n  s.onended = fin; setTimeout(fin, d * 1000 + 400);\n  src = s; s.start(0, off || 0, d);")
rep("const b64 = s => {", "const spellKey = (pid, lang) => 'sp|' + lang + '|' + pid;\nconst b64 = s => {")
rep("const getBuf = async key => {\n  if (bufs.has(key)) return bufs.get(key);\n  const c = ctx(); if (!c) return null;\n  const p = new Promise((ok, bad) => c.decodeAudioData(b64(AUD[key]), ok, bad));",
    "const getBuf = async key => {\n  if (bufs.has(key)) return bufs.get(key);\n  const c = ctx(); if (!c) return null;\n  const raw = key.startsWith('sp|') ? SPELL[key.slice(3)].a : AUD[key];\n  const p = new Promise((ok, bad) => c.decodeAudioData(b64(raw), ok, bad));")
rep("if (t.classList.contains('syl')) { const row = t.closest('.row'); const L = LANGS.find(l => l.k === row.dataset.l); sayEl(t, t.dataset.s, L.voice, .65); return; }",
    "if (t.classList.contains('syl')) { sylClick(t); return; }")
import re as _re
m = _re.search(r"async function spell\(row\) \{.*?\n\}\n", t, _re.S)
assert m
t = t[:m.start()] + """function sylClick(el) {
  const row = el.closest('.row'); const L = LANGS.find(l => l.k === row.dataset.l);
  const k = [...row.querySelectorAll('.syl')].indexOf(el);
  const sp = SPELL[L.k + '|' + cur];
  stop(); const id = runId; el.classList.add('on');
  const p = sp ? playClip(spellKey(cur, L.k), id, sp.s[k][0], sp.s[k][1] - sp.s[k][0]) : say(el.dataset.s, L.voice, .65);
  p.then(() => { if (id === runId) el.classList.remove('on'); });
}
async function spell(row) {
  stop(); const id = runId;
  const L = LANGS.find(l => l.k === row.dataset.l);
  const syls = [...row.querySelectorAll('.syl')];
  const sp = SPELL[L.k + '|' + cur];
  if (sp) {
    await getBuf(spellKey(cur, L.k)).catch(() => {});
    if (id !== runId) return;
    const timers = sp.s.map(([a, b], k) => [setTimeout(() => { if (id === runId) { syls.forEach(s => s.classList.remove('on')); syls[k] && syls[k].classList.add('on'); } }, a * 1000),
                                            setTimeout(() => { if (id === runId && syls[k]) syls[k].classList.remove('on'); }, b * 1000)]);
    await playClip(spellKey(cur, L.k), id);
    timers.flat().forEach(clearTimeout); clearHl();
  } else {
    for (const s of syls) {
      if (id !== runId) return;
      s.classList.add('on'); await say(s.dataset.s, L.voice, .65); s.classList.remove('on');
      await wait(350);
    }
  }
  if (id !== runId) return;
  await wait(300);
  if (id !== runId) return;
  syls.forEach(s => s.classList.add('on'));
  await say(nameOf(DATA[cur-1], L.k), L.voice, .8, 'w');
  if (id === runId) syls.forEach(s => s.classList.remove('on'));
}
""" + t[m.end():]

data = open(f'{S}/data.json', encoding='utf-8').read()
img = {i: 'data:image/webp;base64,' + base64.b64encode(open(f'{S}/app/img/{i}.webp', 'rb').read()).decode() for i in range(1, 152)}
idx = json.load(open(f'{S}/gen/audio/index.json', encoding='utf-8'))
aud, missing = {}, []
for k, f in idx.items():
    p = f'{S}/gen/audio/{f}'
    if os.path.exists(p) and os.path.getsize(p) > 0: aud[k] = base64.b64encode(open(p, 'rb').read()).decode()
    else: missing.append(k)
J = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
seg = json.load(open(f'{S}/gen/spell_seg.json'))
spell = {}
for key, segs in seg.items():
    pid, lang = key.split('_')
    spell[f'{lang}|{pid}'] = {'a': base64.b64encode(open(f'{S}/gen/spell/{key}.mp3', 'rb').read()).decode(), 's': segs}
LI = {'en': 1, 'ru': 2, 'de': 3, 'fr': 4}
need = set()
for p in json.loads(data):
    for lang, i in LI.items():
        if f'{lang}|{p[0]}' not in spell:
            for w in p[i].split(' '):
                for s_ in w.split('-'): need.add(f'{lang}|s|{s_}')
aud = {k: v for k, v in aud.items() if '|s|' not in k or k in need}
print('spelled', len(spell), 'fallback syllables', len(need))
t = t.replace('/*DATA*/', data).replace('/*IMG*/', J(img)).replace('/*AUD*/', J(aud)).replace('/*SPELL*/', J(spell))
open(OUT, 'w', encoding='utf-8').write(t)
print('clips', len(aud), 'missing', len(missing), missing[:10], 'size MB', round(os.path.getsize(OUT) / 1e6, 1))
