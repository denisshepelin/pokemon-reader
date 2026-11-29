# Split spelled clips ("Pi... ka... chu...") into syllable time ranges by silence.
# usage: segment.py JOBS.json CLIPDIR OUT.json
import sys, json, math, os, miniaudio
jobs = json.load(open(sys.argv[1], encoding='utf-8')); D = sys.argv[2]
SR = 24000; FR = 240  # 10 ms frames
out, bad = {}, []
split_used = set()
for j in jobs:
    f = os.path.join(D, j['id'] + '.mp3')
    if not os.path.exists(f): bad.append((j['id'], 'missing')); continue
    s = miniaudio.decode_file(f, output_format=miniaudio.SampleFormat.SIGNED16, nchannels=1, sample_rate=SR).samples
    rms = [math.sqrt(sum(x * x for x in s[i:i + FR]) / FR) for i in range(0, len(s) - FR, FR)]
    peak = max(rms) if rms else 0
    th = max(250, 0.06 * peak)
    n = j['n']
    for bridge, thf in ((15, 1), (8, 1), (5, 1.6), (3, 2.5)):
        regs = []  # [start_frame, end_frame)
        for i, r in enumerate(rms):
            if r > th * thf:
                if regs and i - regs[-1][1] <= bridge: regs[-1][1] = i + 1
                else: regs.append([i, i + 1])
        regs = [r for r in regs if r[1] - r[0] >= 4]  # drop clicks < 40 ms
        if len(regs) >= n: break
    while len(regs) > n:  # merge across the smallest gap
        k = min(range(len(regs) - 1), key=lambda k: regs[k + 1][0] - regs[k][1])
        regs[k:k + 2] = [[regs[k][0], regs[k + 1][1]]]
    tries = 0
    while 0 < len(regs) < n and tries < 5:  # split the longest region at its quietest point
        tries += 1
        k = max(range(len(regs)), key=lambda k: regs[k][1] - regs[k][0])
        a_, b_ = regs[k]; L_ = b_ - a_
        if L_ < 20: break
        lo_, hi_ = a_ + int(L_ * .25), a_ + int(L_ * .75)
        c = min(range(lo_, hi_), key=lambda i: sum(rms[i - 2:i + 3]))
        regs[k:k + 1] = [[a_, c], [c + 1, b_]]
        split_used.add(j['id'])
    if len(regs) != n: bad.append((j['id'], f'found {len(regs)} of {n}')); continue
    total = len(rms)
    segs = []
    for k, (a, b) in enumerate(regs):
        lo = (regs[k - 1][1] + a) / 2 if k else 0
        hi = (b + regs[k + 1][0]) / 2 if k < n - 1 else total
        st = max(lo, a - 6); en = min(hi, b + 10)   # 60 ms lead-in, 100 ms tail
        segs.append([round(st / 100, 3), round(en / 100, 3)])
    out[j['id']] = segs
json.dump(out, open(sys.argv[3], 'w'))
print('segmented', len(out), 'bad', len(bad), 'dip-split', len(split_used), sorted(split_used)[:30]); [print(' ', b) for b in bad[:40]]
