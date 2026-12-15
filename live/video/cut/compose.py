import json, glob, subprocess, imageio_ffmpeg
FF = imageio_ffmpeg.get_ffmpeg_exe()
S = glob.glob('raw-scripted/*.webm')[0]; L = glob.glob('raw-live/*.webm')[0]
ms = {m['name']: m for m in json.load(open('marks-scripted.json'))}
ml = {m['name']: m for m in json.load(open('marks-live.json'))}
CROP = 'crop=1150:719:290:181,scale=1440:900'
segs = []  # (input index, start s, end s, crop?, speed)
def add(i, s, e, crop=True, sp=1.0, fi=True, fo=True): segs.append((i, s / 1000, e / 1000, crop, sp, fi, fo))
t = ms['title']; add(0, t['s'], t['e'], False)
for n in ['spec', 'approvals', 'status', 'checker']:
    for p in ms[n]['parts']: add(0, p['s'], p['e'])
c = ml['live-card']; add(1, c['s'], c['e'], False)
th = ml['live-thread']; f0, f1 = th['fast']; add(1, th['s'], f0, fo=False); add(1, f0, f1, True, 4.0, False, False); add(1, f1, th['e'], fi=False)
g = ml['live-goals']; add(1, g['s'], g['e'])
for p in ms['score']['parts']: add(0, p['s'], p['e'])
e = ms['end']; add(0, e['s'], e['e'], False)
fc, outs, total = [], [], 0
for k, (i, s, e2, crop, sp, fi, fo) in enumerate(segs):
    d = (e2 - s) / sp; total += d
    chain = f"[{i}:v]trim={s:.3f}:{e2:.3f},setpts=(PTS-STARTPTS)/{sp}" + (f",{CROP}" if crop else "") + ",setsar=1,fps=30,format=yuv420p"
    if fi: chain += ",fade=t=in:st=0:d=0.25"
    if fo: chain += f",fade=t=out:st={max(0, d - 0.25):.3f}:d=0.25"
    fc.append(chain + f"[v{k}]"); outs.append(f"[v{k}]")
fc.append("".join(outs) + f"concat=n={len(segs)}:v=1:a=0[out]")
cmd = [FF, '-y', '-loglevel', 'error', '-i', S, '-i', L, '-filter_complex', ";".join(fc), '-map', '[out]', '-c:v', 'libx264', '-preset', 'slow', '-crf', '22', '-movflags', '+faststart', 'claude-goals-2min.mp4']
subprocess.run(cmd, check=True)
print(f"{len(segs)} segments, {total:.1f}s")
