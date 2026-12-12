#!/usr/bin/env python3
"""Generador de reels de @elcuadernodelahorro (estilo cuaderno).

Uso:
    python3 tools/reelgen.py reels.json id1 id2 ...      -> out/<id>_s.mp4, out/<id>.wav, reels/<id>_base.mp4

reels.json: {"<id>": {"voice": <segundos de la voz>, "seg": [textos por escena],
                      "scenes": [ {t: hook|two|bars|count|end, ...}, ... ]}}

Escenas:
  hook : top, note (texto del billete), hi (resaltado amarillo), stamp (sello rojo)
  two  : a [líneas azul], b [líneas rojo], hi
  bars : head, items [[etiqueta, valor], ...], dec (decimales, opcional), unit (por defecto " €"), foot
  count: head, sub, to, from, dec, unit, foot
  end  : a [líneas], b [líneas], cta
"""
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, FPS = 1080, 1920, 30
BG = (244, 238, 221); LINE = (197, 207, 224); MARGIN = (232, 165, 152)
NAVY = (28, 37, 65); RED = (217, 64, 48); GREEN = (31, 138, 106); YEL = (251, 216, 75)
GREY = (107, 115, 135); LABEL = (74, 79, 92); WHITE = (246, 250, 248)
F = '/usr/share/fonts/opentype/inter/'
SERIF = '/usr/share/fonts/truetype/google-fonts/ofl/crimsontext/CrimsonText-Regular.ttf'
_fc = {}
def font(kind, size):
    k = (kind, size)
    if k not in _fc:
        path = {'xb': F + 'Inter-ExtraBold.otf', 'b': F + 'Inter-Bold.otf', 'sb': F + 'Inter-SemiBold.otf',
                'blk': F + 'Inter-Black.otf', 'serif': SERIF}[kind]
        _fc[k] = ImageFont.truetype(path, size)
    return _fc[k]

MINS = {'hook': 3.0, 'two': 3.6, 'bars': 4.8, 'count': 4.4, 'end': 4.2}

def fit(total, seg, types):
    w = [max(1, len(s)) for s in seg]
    d = [total * x / sum(w) for x in w]
    for _ in range(10):
        fixed = [i for i, t in enumerate(types) if d[i] < MINS[t]]
        for i in fixed: d[i] = MINS[types[i]]
        free = [i for i in range(len(d)) if i not in fixed]
        rest = total - sum(d[i] for i in fixed)
        fw = sum(w[i] for i in free)
        for i in free: d[i] = rest * w[i] / fw
        if all(d[i] >= MINS[types[i]] - 1e-6 for i in range(len(d))): break
    return [round(x, 2) for x in d]

def es(n, dec=0):
    s = f"{n:,.{dec}f}".replace(',', 'X').replace('.', ',').replace('X', '.')
    return s

def ease(x):
    x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3

def wrap(draw, text, fnt, width):
    words, lines, cur = text.split(), [], ''
    for wd in words:
        t = (cur + ' ' + wd).strip()
        if draw.textlength(t, font=fnt) <= width: cur = t
        else:
            if cur: lines.append(cur)
            cur = wd
    if cur: lines.append(cur)
    return lines

def background(t):
    img = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(img)
    off = (t * 8) % 96
    y = -off + 60
    while y < H:
        d.line([(0, y), (W, y)], fill=LINE, width=2); y += 96
    d.line([(62, 0), (62, H)], fill=MARGIN, width=3)
    d.text((100, 172), 'el cuaderno del ahorro', font=font('serif', 40), fill=LABEL)
    return img

def paste_text(img, xy, text, fnt, fill, alpha, dy=0):
    if alpha <= 0: return
    layer = Image.new('RGBA', img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
    ld.text((xy[0], xy[1] + dy), text, font=fnt, fill=fill + (int(255 * alpha),))
    img.paste(layer, (0, 0), layer)

def appear(t, start, dur=0.35):
    a = ease((t - start) / dur); return a, int((1 - a) * 30)

def fit_font(draw, text, kind, size, width):
    while size > 20 and draw.textlength(text, font=font(kind, size)) > width: size -= 4
    return font(kind, size)

def draw_hook(img, s, t):
    d = ImageDraw.Draw(img)
    a, dy = appear(t, 0.05)
    f = fit_font(d, s['top'], 'xb', 92, 860)
    paste_text(img, (100, 340), s['top'], f, NAVY, a, dy)
    # billete
    p = ease((t - 0.3) / 0.45)
    if p > 0:
        bw, bh = 850, 420
        note = Image.new('RGBA', (bw + 60, bh + 60), (0, 0, 0, 0)); nd = ImageDraw.Draw(note)
        nd.rounded_rectangle([22, 22, 22 + bw, 22 + bh], 26, fill=(160, 160, 150, 110))
        nd.rounded_rectangle([0, 0, bw, bh], 26, fill=GREEN + (255,))
        nd.rounded_rectangle([34, 34, bw - 34, bh - 34], 16, outline=(214, 245, 232, 255), width=6)
        for cx in (145, bw - 145):
            nd.ellipse([cx - 110, bh / 2 - 110, cx + 110, bh / 2 + 110], outline=(150, 210, 185, 200), width=4)
        nf = fit_font(nd, s['note'], 'xb', 150, bw - 140)
        tw = nd.textlength(s['note'], font=nf)
        bb = nd.textbbox((0, 0), s['note'], font=nf)
        nd.text(((bw - tw) / 2, (bh - (bb[3] - bb[1])) / 2 - bb[1]), s['note'], font=nf, fill=WHITE + (255,))
        note = note.rotate(2.0, resample=Image.BICUBIC, expand=True)
        sc = 0.85 + 0.15 * p
        nw, nh = int(note.width * sc), int(note.height * sc)
        note = note.resize((nw, nh), Image.BICUBIC)
        if p < 1:
            al = note.split()[3].point(lambda v: int(v * p)); note.putalpha(al)
        img.paste(note, (int(540 - nw / 2 + 10), int(775 - nh / 2)), note)
    a, dy = appear(t, 0.8)
    if a > 0:
        hf = fit_font(d, s['hi'], 'xb', 80, 820)
        tw = d.textlength(s['hi'], font=hf)
        lay = Image.new('RGBA', img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
        ld.polygon([(92, 1040 + dy), (100 + tw + 22, 1036 + dy), (100 + tw + 18, 1122 + dy), (94, 1126 + dy)], fill=YEL + (int(255 * a),))
        ld.text((100, 1030 + dy), s['hi'], font=hf, fill=NAVY + (int(255 * a),))
        img.paste(lay, (0, 0), lay)
    a, _ = appear(t, 1.2, 0.3)
    if a > 0 and s.get('stamp'):
        sf = font('xb', 58)
        tw = d.textlength(s['stamp'], font=sf)
        st = Image.new('RGBA', (int(tw) + 90, 130), (0, 0, 0, 0)); sd = ImageDraw.Draw(st)
        sd.rounded_rectangle([6, 6, tw + 84, 124], 16, outline=RED + (255,), width=8)
        sd.text((45, 22), s['stamp'], font=sf, fill=RED + (255,))
        st = st.rotate(3, resample=Image.BICUBIC, expand=True)
        sc = 1.25 - 0.25 * a
        st = st.resize((int(st.width * sc), int(st.height * sc)), Image.BICUBIC)
        al = st.split()[3].point(lambda v: int(v * a)); st.putalpha(al)
        img.paste(st, (int(540 - st.width / 2), int(1300 - st.height / 2)), st)

def draw_lines_block(img, lines, color, y, size, t0, t, step=0.18):
    d = ImageDraw.Draw(img)
    for i, ln in enumerate(lines):
        f = fit_font(d, ln, 'xb', size, 880)
        a, dy = appear(t, t0 + i * step)
        paste_text(img, (100, y), ln, f, color, a, dy)
        y += int(size * 1.2)
    return y

def draw_two(img, s, t):
    y = draw_lines_block(img, s['a'], NAVY, 440, 88, 0.05, t)
    y = draw_lines_block(img, s['b'], RED, y + 70, 88, 0.45, t)
    if s.get('hi'):
        d = ImageDraw.Draw(img)
        a, dy = appear(t, 0.95)
        if a > 0:
            hf = fit_font(d, s['hi'], 'xb', 52, 860)
            tw = d.textlength(s['hi'], font=hf)
            lay = Image.new('RGBA', img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
            yy = y + 70 + dy
            ld.rectangle([92, yy - 6, 100 + tw + 16, yy + 70], fill=YEL + (int(255 * a),))
            ld.text((100, yy), s['hi'], font=hf, fill=NAVY + (int(255 * a),))
            img.paste(lay, (0, 0), lay)

def draw_foot(img, s, t):
    if not s.get('foot'): return
    d = ImageDraw.Draw(img); f = font('sb', 31)
    a, _ = appear(t, 0.6, 0.5)
    y = 1515
    for ln in wrap(d, s['foot'], f, 860):
        paste_text(img, (100, y), ln, f, GREY, a); y += 43

def draw_bars(img, s, t):
    d = ImageDraw.Draw(img)
    a, dy = appear(t, 0.05)
    hf = fit_font(d, s['head'], 'xb', 56, 880)
    paste_text(img, (100, 300), s['head'], hf, NAVY, a, dy)
    items = s['items']; mx = max(v for _, v in items)
    dec = s.get('dec', 0); unit = s.get('unit', ' €')
    y = 450
    for i, (lab, v) in enumerate(items):
        st = 0.3 + i * 0.55
        a, dy = appear(t, st)
        lf = fit_font(d, lab, 'sb', 48, 880)
        paste_text(img, (100, y), lab, lf, NAVY, a, dy)
        g = ease((t - st - 0.15) / 0.9)
        last = i == len(items) - 1
        col = RED if last else GREY
        full = 830 * v / mx
        bw = max(84, full * g)
        if g > 0:
            d.rounded_rectangle([100, y + 66, 100 + bw, y + 176], 16, fill=col)
            txt = es(v * g, dec) + unit
            vf = font('xb', 64)
            tw = d.textlength(txt, font=vf)
            if bw - 40 >= tw:
                d.text((100 + bw - tw - 28, y + 82), txt, font=vf, fill=WHITE)
            else:
                d.text((100 + bw + 22, y + 82), txt, font=vf, fill=col)
        y += 270
    draw_foot(img, s, t)

def draw_count(img, s, t):
    d = ImageDraw.Draw(img)
    a, dy = appear(t, 0.05)
    hf = fit_font(d, s['head'], 'xb', 50, 880)
    paste_text(img, (100, 310), s['head'], hf, NAVY, a, dy)
    a, dy = appear(t, 0.3)
    sf = fit_font(d, s['sub'], 'sb', 64, 880)
    tw = d.textlength(s['sub'], font=sf)
    paste_text(img, ((W - tw) / 2 + 20, 720), s['sub'], sf, NAVY, a, dy)
    g = ease((t - 0.5) / 1.6)
    if t > 0.5:
        v = s.get('from', 0) + (s['to'] - s.get('from', 0)) * g
        txt = es(v, s.get('dec', 0)) + s.get('unit', ' €')
        nf = fit_font(d, txt if g < 1 else txt, 'xb', 200, 900)
        # tamaño estable: calcula con el valor final
        fin = es(s['to'], s.get('dec', 0)) + s.get('unit', ' €')
        nf = fit_font(d, fin, 'xb', 200, 900)
        tw = d.textlength(txt, font=nf)
        d.text(((W - tw) / 2 + 20, 870), txt, font=nf, fill=RED)
    draw_foot(img, s, t)

def draw_end(img, s, t):
    y = draw_lines_block(img, s['a'], NAVY, 440, 92, 0.05, t)
    draw_lines_block(img, s['b'], RED, y + 70, 92, 0.4, t)
    d = ImageDraw.Draw(img)
    a, dy = appear(t, 1.0)
    if a > 0:
        lay = Image.new('RGBA', img.size, (0, 0, 0, 0)); ld = ImageDraw.Draw(lay)
        ld.rounded_rectangle([100, 1262 + dy, 980, 1417 + dy], 26, fill=NAVY + (int(255 * a),))
        cf = fit_font(ld, s['cta'], 'b', 40, 800)
        tw = ld.textlength(s['cta'], font=cf)
        ld.text(((1080 - tw) / 2, 1316 + dy), s['cta'], font=cf, fill=WHITE + (int(255 * a),))
        img.paste(lay, (0, 0), lay)

DRAW = {'hook': draw_hook, 'two': draw_two, 'bars': draw_bars, 'count': draw_count, 'end': draw_end}

def frame(scenes, durs, t):
    starts = np.cumsum([0] + durs[:-1])
    i = max(k for k in range(len(scenes)) if starts[k] <= t + 1e-9)
    lt = t - starts[i]
    img = background(t)
    DRAW[scenes[i]['t']](img, scenes[i], lt)
    # fundido de entrada desde la escena anterior
    if i > 0 and lt < 0.2:
        prev = background(t); DRAW[scenes[i - 1]['t']](prev, scenes[i - 1], durs[i - 1])
        img = Image.blend(prev, img, lt / 0.2)
    return img

def music(dur, path, sr=44100):
    tt = np.arange(int(dur * sr)) / sr
    chords = [[220.0, 261.63, 329.63], [174.61, 220.0, 261.63], [261.63, 329.63, 392.0], [196.0, 246.94, 293.66]]
    bar = 2.67
    out = np.zeros_like(tt)
    for k in range(int(dur / bar) + 1):
        c = chords[k % 4]; t0 = k * bar
        m = (tt >= t0) & (tt < t0 + bar + 0.4)
        lt = tt[m] - t0
        env = np.minimum(1, lt / 0.6) * np.exp(-lt * 0.35)
        for f in c:
            out[m] += env * (np.sin(2 * np.pi * f * lt) + 0.25 * np.sin(4 * np.pi * f * lt)) * 0.18
        for j in range(4):  # arpegio suave
            ts = t0 + j * bar / 4; mm = (tt >= ts) & (tt < ts + 0.6)
            l2 = tt[mm] - ts
            out[mm] += np.sin(2 * np.pi * c[j % 3] * 2 * l2) * np.exp(-l2 * 6) * 0.12
    fade = np.minimum(1, np.minimum(tt / 1.0, (dur - tt) / 1.5))
    out *= np.clip(fade, 0, 1)
    out = out / (np.abs(out).max() + 1e-9) * 0.8
    st = np.stack([out, out], 1)
    import wave
    with wave.open(path, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((st * 32767).astype('<i2').tobytes())

def render(rid, spec, outdir, reelsdir):
    scenes = spec['scenes']
    total = spec['voice'] + 0.6
    durs = fit(total, spec['seg'], [s['t'] for s in scenes])
    n = int(round(sum(durs) * FPS))
    silent = os.path.join(outdir, f'{rid}_s.mp4')
    p = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                          '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20',
                          '-pix_fmt', 'yuv420p', silent], stdin=subprocess.PIPE)
    for k in range(n):
        p.stdin.write(frame(scenes, durs, k / FPS).tobytes())
    p.stdin.close(); p.wait()
    wav = os.path.join(outdir, f'{rid}.wav'); music(sum(durs), wav)
    base = os.path.join(reelsdir, f'{rid}_base.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', silent, '-i', wav, '-c:v', 'copy', '-af', 'volume=0.14',
                    '-ar', '44100', '-ac', '2', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', base], check=True)
    print(rid, durs, round(sum(durs), 2))

if __name__ == '__main__':
    spec = json.load(open(sys.argv[1]))
    here = os.path.dirname(os.path.abspath(__file__))
    outdir = os.path.join(here, '..', 'out'); os.makedirs(outdir, exist_ok=True)
    reelsdir = os.path.join(here, '..', 'reels')
    for rid in sys.argv[2:]:
        render(rid, spec[rid], outdir, reelsdir)
