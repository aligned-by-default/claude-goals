import json, subprocess, imageio_ffmpeg
FF = imageio_ffmpeg.get_ffmpeg_exe()
d = json.load(open('captimeline.json')); texts = d['texts']
ins = ['-i', 'pic.mp4']
for i in range(len(texts)): ins += ['-loop', '1', '-t', str(d['total']), '-i', f'caps/c{i}.png']
fc = ['[0:v]pad=1440:1020:0:120:color=0x141413[b0]']
last = 'b0'
for k, (a, b, c) in enumerate(d['iv']):
    j = texts.index(c) + 1
    fc.append(f"[{last}][{j}:v]overlay=0:0:enable='between(t,{a:.3f},{b:.3f})'[b{k+1}]"); last = f'b{k+1}'
subprocess.run([FF, '-y', '-loglevel', 'error', *ins, '-filter_complex', ";".join(fc), '-map', f'[{last}]', '-t', str(d['total']),
                '-c:v', 'libx264', '-preset', 'slow', '-crf', '22', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', 'claude-goals-2min.mp4'], check=True)
print('ok')
