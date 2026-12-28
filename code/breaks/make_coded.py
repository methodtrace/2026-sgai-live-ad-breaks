"""Media whose every frame carries a machine-readable program number and frame number.

The top 40 lines of each 640x360 frame are 20 blocks: white, black, 3 bits of program, 14 bits of frame number,
1 parity bit. A page can decode the frame it has just presented, so the record of a run is the list of frames shown.
usage: make_coded.py <outdir>     (numpy, ffmpeg)
"""
import os, subprocess, sys
import numpy as np
PROG = {'main': (0, 300, (48, 48, 48), 1000), 'ad_a': (1, 8, (139, 26, 26), 600), 'ad_b': (2, 8, (26, 58, 139), 800),
        'ad_l': (3, 32, (26, 107, 42), 400)}


def bits(prog, n):
    b = [int(x) for x in f'{prog:03b}{n:014b}']
    return [1, 0] + b + [sum(b) % 2]


def make(name, out):
    prog, secs, bg, hz = PROG[name]
    d = os.path.join(out, name); os.makedirs(d, exist_ok=True)
    cmd = ['ffmpeg', '-nostdin', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '640x360', '-r', '30', '-i', '-',
           '-f', 'lavfi', '-i', f'sine=frequency={hz}:sample_rate=48000:duration={secs}', '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p',
           '-b:v', '300k', '-maxrate', '300k', '-bufsize', '600k', '-g', '60', '-keyint_min', '60', '-sc_threshold', '0', '-bf', '0', '-c:a', 'aac', '-b:a', '64k', '-ac', '2',
           '-map', '0:v', '-map', '1:a', '-f', 'dash', '-seg_duration', '2', '-use_template', '1', '-use_timeline', '0',
           '-init_seg_name', 'init-$RepresentationID$.mp4', '-media_seg_name', 'chunk-$RepresentationID$-$Number$.m4s',
           '-adaptation_sets', 'id=0,streams=v id=1,streams=a', os.path.join(d, 'manifest.mpd')]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    base = np.empty((360, 640, 3), np.uint8); base[:] = bg
    for n in range(secs * 30):
        f = base.copy()
        f[:40] = np.repeat(np.array(bits(prog, n), np.uint8) * 255, 32)[None, :, None]
        x = (n * 8) % 600; f[180:220, x:x + 40] = 255          # something that moves, for the eye
        p.stdin.write(f.tobytes())
    p.stdin.close()
    if p.wait():
        sys.exit('ffmpeg failed: ' + name)


if __name__ == '__main__':
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(os.cpu_count()) as ex:
        list(ex.map(lambda n: make(n, sys.argv[1]), PROG))
