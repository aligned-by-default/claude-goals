"""2-min cut without the live segment; captions rendered in a band below the picture."""
import json, glob, subprocess, os, imageio_ffmpeg
FF = imageio_ffmpeg.get_ffmpeg_exe()
S = glob.glob('raw-scripted/*.webm')[0]
ms = {m['name']: m for m in json.load(open('marks-scripted.json'))}
caps = json.load(open('caps-scripted.json'))
CROP = 'crop=1150:719:290:181,scale=1440:900'
segs = []
def add(s, e, crop=True, capt=True): segs.append((s / 1000, e / 1000, crop, capt))
add(ms['title']['s'], ms['title']['e'], False, False)
for n in ['spec', 'approvals', 'status', 'checker', 'score']:
    for p in ms[n]['parts']: add(p['s'], p['e'])
add(ms['end']['s'], ms['end']['e'], False, False)
def cap_at(t):
    c = None
    for ev in caps:
        if ev['t'] / 1000 <= t: c = ev['c']
    return c
# caption intervals in output time
iv, off = [], 0.0
for s, e, crop, capt in segs:
    if capt:
        pts = sorted({s, e} | {ev['t'] / 1000 for ev in caps if s < ev['t'] / 1000 < e})
        for a, b in zip(pts, pts[1:]):
            c = cap_at(a + 1e-3)
            if c:
                if iv and iv[-1][2] == c and abs(iv[-1][1] - (off + a - s)) < 0.05: iv[-1][1] = off + b - s
                else: iv.append([off + a - s, off + b - s, c])
    off += e - s
total = off
texts = sorted({c for _, _, c in iv})
json.dump({'texts': texts}, open('captexts.json', 'w'))
# 1) picture track
fc, outs = [], []
for k, (s, e, crop, capt) in enumerate(segs):
    d = e - s
    ch = f"[0:v]trim={s:.3f}:{e:.3f},setpts=PTS-STARTPTS" + (f",{CROP}" if crop else "") + f",setsar=1,fps=30,format=yuv420p,fade=t=in:st=0:d=0.25,fade=t=out:st={max(0, d - 0.25):.3f}:d=0.25[v{k}]"
    fc.append(ch); outs.append(f"[v{k}]")
fc.append("".join(outs) + f"concat=n={len(segs)}:v=1:a=0[out]")
subprocess.run([FF, '-y', '-loglevel', 'error', '-i', S, '-filter_complex', ";".join(fc), '-map', '[out]', '-c:v', 'libx264', '-crf', '16', '-preset', 'fast', 'pic.mp4'], check=True)
json.dump({'iv': iv, 'texts': texts, 'total': total}, open('captimeline.json', 'w'), indent=1)
print(len(segs), 'segments', round(total, 1), 's;', len(iv), 'caption spans;', len(texts), 'texts')
