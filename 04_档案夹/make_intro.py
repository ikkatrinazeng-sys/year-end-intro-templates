"""9:16 archive-folder year-end intro, v2.
Usage: python make_intro.py out.mp4 [素材1 ... 素材6]   (out.png -> preview stills)
每个素材可以是照片或视频；视频可写成 clip.mov@2.5 表示从第 2.5 秒开始。"""
import sys, os, math, random, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps

W, H, FPS = 1080, 1920, 30
F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts") + "/"
def font(name, sz): return ImageFont.truetype(F + name, sz)
TITLE = lambda s: font("DarumadropOne-Regular.ttf", s)
ROUND = lambda s: font("Jua-Regular.ttf", s)
HAND = lambda s: font("Gaegu-Bold.ttf", s)
CNHAND = lambda s: font("LongCang-Regular.ttf", s)
CN = lambda s: font("ZCOOLKuaiLe-Regular.ttf", s)

YELLOW, BROWN, GREEN, PINK = (250, 212, 78), (96, 64, 44), (150, 166, 122), (247, 180, 208)
INK = (78, 42, 34)
SS = 2  # supersample for shapes

# ---------------- easing ----------------
def clamp(t): return min(max(t, 0.0), 1.0)
def ease_io(t): t = clamp(t); return t * t * (3 - 2 * t)
def ease_out(t): t = clamp(t); return 1 - (1 - t) ** 3
def back_out(t, s=1.4):
    t = clamp(t) - 1; return 1 + t * t * ((s + 1) * t + s)

# ---------------- photos ----------------
PLACE = [((247, 205, 180), (214, 160, 140)), ((178, 206, 222), (120, 160, 190)), ((205, 220, 170), (150, 175, 120)),
         ((236, 196, 214), (190, 140, 170)), ((240, 222, 170), (200, 170, 110)), ((190, 196, 230), (140, 140, 200))]
PHOTOS = sys.argv[2:]
def placeholder(i, w, h):
    a, b = PLACE[i % 6]
    g = np.linspace(0, 1, h)[:, None, None]
    arr = (np.array(a) * (1 - g) + np.array(b) * g).repeat(w, 1).astype(np.uint8)
    im = Image.fromarray(arr); d = ImageDraw.Draw(im)
    cx, cy = w // 2, h // 2 - 20
    d.rounded_rectangle([cx - 70, cy - 45, cx + 70, cy + 50], 16, outline="white", width=7)
    d.ellipse([cx - 28, cy - 22, cx + 28, cy + 34], outline="white", width=7)
    t = f"照片 {i + 1}"; f = CN(54); d.text((cx - d.textlength(t, font=f) / 2, cy + 75), t, font=f, fill="white")
    return im
# ---- video slots ----
# 每个位置既可以给照片，也可以给视频。视频可写成 "clip.mov@2.5"，表示从第 2.5 秒开始取。
# 视频会按 30fps 抽帧、居中裁成该位置的比例；从这个位置出现的那一刻开始播放，素材不够长就停在最后一帧。
VIDEO_EXT = (".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm", ".3gp")
TMP = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".frames")
def split_src(i):
    if i >= len(PHOTOS): return None, 0.0
    src, off = PHOTOS[i], 0.0
    if "@" in src and not os.path.exists(src):
        src, o = src.rsplit("@", 1); off = float(o)
    return src, off
def is_video(i):
    src, _ = split_src(i)
    return bool(src) and src.lower().endswith(VIDEO_EXT)
# 抽帧交给合集里共用的 media.py（会把 iPhone HDR 正确转成普通色彩、保持方向、长视频跳过开头）
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from media import Clip as _Clip
def Clip(i, w, h, need):
    return _Clip(PHOTOS[i], w, h, need, f"tab{i + 1}")
def photo(i, w, h):
    if i < len(PHOTOS) and not is_video(i): return ImageOps.fit(Image.open(split_src(i)[0]).convert("RGB"), (w, h), Image.LANCZOS)
    return placeholder(i, w, h)
def card(i, w, h, border=14):
    c = Image.new("RGBA", (w + 60, h + 60), (0, 0, 0, 0))
    sh = Image.new("RGBA", c.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle([34, 38, w + 30, h + 34], fill=(0, 0, 0, 80))
    c.alpha_composite(sh.filter(ImageFilter.GaussianBlur(12)))
    ImageDraw.Draw(c).rectangle([30, 30, w + 29, h + 29], fill=(253, 251, 246, 255))
    c.paste(photo(i, w - 2 * border, h - 2 * border), (30 + border, 30 + border))
    return c

# ---------------- stickers ----------------
def paste(base, im, x, y, rot=0):
    if rot: im = im.rotate(rot, expand=True, resample=Image.BICUBIC)
    base.alpha_composite(im, (int(x), int(y)))
def vtext(d, x, y, text, f, fill, step):
    for k, ch in enumerate(text):
        d.text((x - d.textlength(ch, font=f) / 2, y + k * step), ch, font=f, fill=fill)
def cd(size):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for r in range(size // 2, 0, -2):
        t = r / (size / 2)
        d.ellipse([size / 2 - r] * 2 + [size / 2 + r] * 2, fill=(int(175 + 50 * math.sin(t * 9)), int(178 + 45 * math.sin(t * 7 + 1)), int(205 + 35 * math.sin(t * 5 + 2)), 255))
    d.ellipse([size * .36] * 2 + [size * .64] * 2, fill=(240, 205, 215, 255))
    d.ellipse([size * .46] * 2 + [size * .54] * 2, fill=(0, 0, 0, 0))
    return im
def flower(size, col=(240, 160, 190)):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    c, r = size / 2, size * .22
    for k in range(5):
        a = k * 2 * math.pi / 5 - math.pi / 2; x, y = c + math.cos(a) * r, c + math.sin(a) * r
        d.ellipse([x - r, y - r, x + r, y + r], fill=col + (255,), outline=(205, 120, 150, 255), width=2)
    d.ellipse([c - r * .45, c - r * .45, c + r * .45, c + r * .45], fill=(250, 215, 90, 255))
    return im
def stamp(w, h, col):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, h - 1], fill=(252, 250, 244, 255))
    for x in range(6, w, 13):
        d.ellipse([x - 4, -4, x + 4, 4], fill=(0, 0, 0, 0)); d.ellipse([x - 4, h - 4, x + 4, h + 4], fill=(0, 0, 0, 0))
    d.rectangle([9, 9, w - 10, h - 10], fill=col + (255,))
    d.text((15, h - 42), "2026", font=ROUND(26), fill=(255, 255, 255))
    return im
def note(w, h):
    im = Image.new("RGBA", (w, h), (252, 251, 246, 255)); d = ImageDraw.Draw(im)
    for y in range(40, h - 10, 26): d.line([(12, y), (w - 12, y)], fill=(200, 205, 225), width=2)
    random.seed(w)
    for y in range(34, h - 20, 26):
        x = 16
        while x < w - 30:
            l = random.randint(10, 40); d.line([(x, y - 6), (x + l, y - 8)], fill=(90, 90, 120), width=2); x += l + 8
    return im
def calendar(w, h):
    im = Image.new("RGBA", (w, h), (250, 250, 250, 255)); d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w, 26], fill=(60, 90, 200)); d.text((8, 0), "DEC", font=ROUND(24), fill="white")
    d.text((w / 2 - d.textlength("12", font=TITLE(80)) / 2, 30), "12", font=TITLE(80), fill=(40, 70, 190))
    return im
def gingham(size):
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    pat = Image.new("RGBA", (size, size), (255, 255, 255, 255)); d = ImageDraw.Draw(pat)
    for k in range(0, size, 14):
        d.rectangle([k, 0, k + 6, size], fill=(90, 120, 220, 150)); d.rectangle([0, k, size, k + 6], fill=(90, 120, 220, 150))
    m = Image.new("L", (size, size), 0); ImageDraw.Draw(m).ellipse([0, 0, size - 1, size - 1], fill=255)
    im.paste(pat, (0, 0), m); return im
def kraft(w, h):
    im = Image.new("RGBA", (w, h), (196, 160, 112, 255)); d = ImageDraw.Draw(im)
    d.text((10, h - 50), "LOVE", font=ROUND(30), fill=INK); return im

# ---------------- folder pages ----------------
TABW, CH = 74, 70           # tab protrusion and chamfer
SM = 50                     # shadow margin on the left of the layer
CORNER_R = 16               # 标签折角的圆角大小（0 = 尖角）
def folder_mask(pw, ty0, ty1):
    m = Image.new("L", ((pw + SM) * SS, H * SS), 0); d = ImageDraw.Draw(m)
    pts = [(TABW, 0), (TABW, ty0), (0, ty0 + CH), (0, ty1 - CH), (TABW, ty1), (TABW, H), (pw, H), (pw, 0)]
    d.polygon([((x + SM) * SS, y * SS) for x, y in pts], fill=255)
    # 把标签的折角磨圆：先模糊再取阈值，凸角凹角都会变成圆角
    m = m.filter(ImageFilter.GaussianBlur(CORNER_R * SS)).point(lambda v: 255 if v >= 128 else 0)
    return m.resize((pw + SM, H), Image.LANCZOS)
def make_page(col, ty0, ty1, label, deco, label_col=INK):
    pw = W + 120
    mask = folder_mask(pw, ty0, ty1)
    layer = Image.new("RGBA", (pw + SM, H), (0, 0, 0, 0))
    sh = Image.new("RGBA", layer.size, (0, 0, 0, 0)); sh.putalpha(mask.point(lambda v: v * 0.40))
    sh = sh.filter(ImageFilter.GaussianBlur(7))     # 投影：小一点、贴近一点
    layer.alpha_composite(sh, (-5, 2))
    body = Image.new("RGBA", layer.size, col + (255,)); body.putalpha(mask)
    layer.alpha_composite(body)
    d = ImageDraw.Draw(layer)
    label(d, SM + TABW / 2 + 4, ty0, ty1, label_col)
    deco(layer)
    return layer
def lbl_preview(d, cx, ty0, ty1, c):
    f = HAND(62); step = 56; n = 7
    vtext(d, cx, (ty0 + ty1) / 2 - n * step / 2, "preview", f, c, step)
def lbl_month(d, cx, ty0, ty1, c):
    f = HAND(64); y = (ty0 + ty1) / 2 - 230
    vtext(d, cx, y, "01", f, c, 52)
    d.line([(cx, y + 118), (cx, y + 168)], fill=c, width=5)
    vtext(d, cx, y + 180, "12", f, c, 52)
    d.text((cx - 32, y + 300), "月", font=CNHAND(76), fill=c)

B = SM + TABW  # body left edge inside the layer
def deco_y(L):
    paste(L, note(150, 190), B + 520, 380, -8); paste(L, stamp(92, 112, (120, 160, 215)), B + 8, 980, 6)
    paste(L, flower(120), B + 500, 1500, 10)
def deco_b(L):
    paste(L, kraft(110, 200), B + 20, 300, -4); paste(L, calendar(110, 130), B + 10, 760, 5)
    paste(L, stamp(90, 110, (230, 120, 90)), B + 700, 1600, -8)
def deco_g(L):
    paste(L, cd(200), B + 40, 260); paste(L, note(130, 160), B + 20, 980, 7); paste(L, gingham(90), B + 40, 1700)
    paste(L, flower(100, (250, 238, 244)), B + 10, 1400, -10)
def deco_p(L):
    paste(L, cd(150), B - 20, 300); paste(L, stamp(84, 104, YELLOW), B + 4, 640, -6)

#            colour  tab y-range  label        deco
SPEC = [(YELLOW, 300, 940, lbl_preview, deco_y, INK),
        (BROWN, 1180, 1820, lbl_preview, deco_b, (246, 226, 200)),
        (GREEN, 150, 790, lbl_preview, deco_g, INK),
        (PINK, 1060, 1840, lbl_month, deco_p, INK)]
pages = [make_page(c, a, b, l, dc, lc) for c, a, b, l, dc, lc in SPEC]

# positions are the tab's left edge in screen space
REST = [620, 740, 850, 960]
ACT = [-12, 18, 48, 78]
# photo cards: (page, photo index, x rel. to body edge, y, w, h, final rot)
CARDS = [(0, 0, 40, 150, 590, 780, -1.5), (0, 1, 50, 990, 590, 800, 1.5),
         (1, 2, 50, 330, 700, 1180, -1),
         (2, 3, 45, 150, 760, 790, 1), (2, 4, 40, 1000, 760, 790, -1)]
card_imgs = [card(i, w, h) for _, i, _, _, w, h, _ in CARDS]
# final pink page: full-bleed photo right of the pink strip
FINAL_X = 150  # strip width on the body
final_img = photo(5, int((W - ACT[3] - TABW - FINAL_X) * 1.08) + 4, int(H * 1.08))

# ---------------- cover ----------------
def gradient_bg():
    y = np.linspace(0, 1, H)[:, None]; x = np.linspace(0, 1, W)[None, :]
    a, b, c = np.array([247, 205, 216]), np.array([250, 232, 220]), np.array([252, 240, 214])
    t = clamp_arr(y * 0.8 + x * 0.2)
    arr = np.where(t[..., None] < .5, a + (b - a) * (t[..., None] * 2), b + (c - b) * ((t[..., None] - .5) * 2))
    return Image.fromarray(arr.astype(np.uint8)).convert("RGBA")
def clamp_arr(a): return np.clip(a, 0, 1)
BG = gradient_bg()
def text_sprite(txt, f, fill):
    d0 = ImageDraw.Draw(Image.new("RGBA", (1, 1))); bb = d0.textbbox((0, 0), txt, font=f)
    im = Image.new("RGBA", (bb[2] - bb[0] + 20, bb[3] - bb[1] + 30), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((10 - bb[0], 10 - bb[1]), txt, font=f, fill=fill); return im
title = text_sprite("2026", TITLE(225), INK)
subs = [text_sprite(s, ROUND(40), INK) for s in ["2026 is coming to an end.", "Here's my summary", "of the year"]]
months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
msprites = [text_sprite("-" + m, ROUND(52), INK) for m in months]
COLX = 330  # centre column for subtitle & months
def fade(im, a):
    if a >= 1: return im
    im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * a))); return im
def cover(t):
    im = BG.copy()
    # title: drop + settle
    p = back_out((t - 0.05) / 0.45, 1.6); s = 1.25 - 0.25 * p
    if t > 0.05:
        ti = title.resize((int(title.width * s), int(title.height * s)), Image.BICUBIC)
        im.alpha_composite(fade(ti, clamp((t - 0.05) / 0.2)), (int(70 + title.width / 2 - ti.width / 2), int(150 + title.height / 2 - ti.height / 2)))
    for k, sp in enumerate(subs):
        a = ease_out((t - 0.35 - k * 0.08) / 0.3)
        if a > 0: im.alpha_composite(fade(sp, a), (int(COLX - sp.width / 2), int(480 + k * 54 + 20 * (1 - a))))
    for k, sp in enumerate(msprites):
        a = ease_out((t - 0.55 - k * 0.045) / 0.3)
        if a > 0: im.alpha_composite(fade(sp, a), (int(COLX - sp.width / 2 - 30 * (1 - a)), 760 + k * 88))
    return im

# ---------------- timeline ----------------
T_TABS = 1.15              # tabs slide in (staggered)
SLIDE = 0.5
STARTS = [2.3, 5.5, 8.6, 11.8]   # 每页停留更久，视频能多看一会儿（原来是 2.3, 3.9, 5.3, 6.9）
POP = 0.32                 # photo pop duration
TOTAL = 15.0
def tab_in(i): return T_TABS + i * 0.1
def page_x(i, t):
    a = back_out((t - tab_in(i)) / 0.45, 1.2)
    x = W + 80 + (REST[i] - W - 80) * a
    s = back_out((t - STARTS[i]) / SLIDE, 0.9)
    return x + (ACT[i] - x) * s
def card_start(ci):
    pg = CARDS[ci][0]; n = [c for c in range(len(CARDS)) if CARDS[c][0] == pg].index(ci)
    return STARTS[pg] + SLIDE * 0.85 + n * 0.22

# 视频位：从出现时刻播到片尾
clips = [Clip(i, w - 28, h - 28, TOTAL - card_start(ci) + 0.2) if is_video(i) else None
         for ci, (_, i, _, _, w, h, _) in enumerate(CARDS)]
final_clip = Clip(5, final_img.width, final_img.height, TOTAL - STARTS[3] + 0.2) if is_video(5) else None

def frame(t):
    im = cover(t)
    for i in range(4):
        x = page_x(i, t)
        if x >= W: continue
        im.alpha_composite(pages[i], (int(round(x)) - SM, 0)) if x - SM >= 0 else im.alpha_composite(pages[i].crop((SM - int(round(x)), 0, pages[i].width, H)), (0, 0))
        bx = x + TABW
        if i == 3 and bx + FINAL_X < W:
            # full-bleed photo travels with the pink page, slow push-in after it lands
            z = 1.08 - 0.08 * ease_out((t - STARTS[3] - SLIDE) / 1.6)
            fw, fh = W - (ACT[3] + TABW) - FINAL_X, H
            fimg = final_clip.at(int(round((t - STARTS[3]) * FPS))) if final_clip else final_img
            src = fimg.resize((int(fw * z), int(fh * z)), Image.BILINEAR)
            ox, oy = (src.width - fw) // 2, (src.height - fh) // 2
            px = int(bx) + FINAL_X; vis = min(fw, W - px)
            crop = src.crop((ox, oy, ox + vis, oy + fh)).convert("RGBA")
            im.alpha_composite(crop, (px, 0))
            shd = Image.new("RGBA", (24, H), (0, 0, 0, 0)); sd = ImageDraw.Draw(shd)
            for k in range(24): sd.line([(k, 0), (k, H)], fill=(0, 0, 0, int(60 * (1 - k / 24) ** 2)))
            im.alpha_composite(shd.crop((0, 0, min(24, W - px), H)), (px, 0))
        for ci, (pg, _, cx, cy, w, h, rot) in enumerate(CARDS):
            if pg != i: continue
            p = (t - card_start(ci)) / POP
            if p <= 0: continue
            s = 0.82 + 0.18 * back_out(p, 2.0); a = clamp(p * 2.5)
            r = rot + (1 - ease_out(p)) * (6 if ci % 2 else -6)
            c = card_imgs[ci]
            if clips[ci]:
                c = c.copy(); c.paste(clips[ci].at(int(round((t - card_start(ci)) * FPS))), (44, 44))
            c2 = c.resize((int(c.width * s), int(c.height * s)), Image.BILINEAR).rotate(r, expand=True, resample=Image.BILINEAR)
            c2 = fade(c2, a)
            px = bx + cx - 30 + w / 2 - c2.width / 2 + 30; py = cy - 30 + h / 2 - c2.height / 2 + 30
            im.alpha_composite(c2, (int(px), int(py))) if px >= 0 else None
    return im.convert("RGB")

# ---------------- sound ----------------
SR = 44100
def click(kind):
    rng = np.random.default_rng(len(kind))
    n = int(SR * 0.09); tt = np.arange(n) / SR
    if kind == "tick":      # crisp shutter/mouse click
        s = rng.standard_normal(n) * np.exp(-tt * 260) * 0.6 + np.sin(2 * np.pi * 3200 * tt) * np.exp(-tt * 180) * 0.5
        s += np.sin(2 * np.pi * 1400 * tt) * np.exp(-tt * 120) * 0.25
    else:                   # "clack": folder landing, a bit lower and fuller
        s = rng.standard_normal(n) * np.exp(-tt * 140) * 0.5 + np.sin(2 * np.pi * 900 * tt) * np.exp(-tt * 70) * 0.45
        s += np.sin(2 * np.pi * 180 * tt) * np.exp(-tt * 40) * 0.4
    s[:int(SR * 0.0015)] *= np.linspace(0, 1, int(SR * 0.0015))
    return s
def swish(dur=0.35):
    rng = np.random.default_rng(3); n = int(SR * dur); tt = np.arange(n) / SR
    x = rng.standard_normal(n); y = np.zeros(n); a = 0.0
    for k in range(n): a += 0.18 * (x[k] - a); y[k] = a     # simple low-pass
    env = np.sin(np.pi * tt / dur) ** 2
    return (x - y) * 0.0 + y * env * 0.35
def build_audio(path):
    track = np.zeros(int(SR * (TOTAL + 0.5)))
    def add(s, at, g=1.0):
        i = int(at * SR); track[i:i + len(s)] += s[:len(track) - i] * g
    add(click("tick"), 0.32, 0.8)                                   # title lands
    for i in range(4): add(click("tick"), tab_in(i) + 0.22, 0.45)   # tabs peek in
    sw = swish()
    for i in range(4):
        add(sw, STARTS[i] - 0.05, 0.9)
        add(click("clack"), STARTS[i] + SLIDE * 0.55, 0.9)
    for ci in range(len(CARDS)): add(click("tick"), card_start(ci) + 0.05, 0.75)
    track = track / max(1e-6, np.abs(track).max()) * 0.8
    pcm = (np.repeat(track[:, None], 2, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())

if __name__ == "__main__":
    out = sys.argv[1]
    if out.endswith(".png"):
        ts = [float(x) for x in os.environ.get("TS", "0.2,1.0,2.0,2.55,3.3,4.6,6.0,7.2,8.5").split(",")]
        for t in ts: frame(t).save(out.replace(".png", f"_{t}.png"))
        sys.exit()
    base = out[:-4]
    build_audio(base + ".wav")
    vtmp = base + ".v.tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                          "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", vtmp], stdin=subprocess.PIPE)
    for n in range(int(TOTAL * FPS)): p.stdin.write(frame(n / FPS).tobytes())
    p.stdin.close(); p.wait()
    tmp = base + ".tmp.mp4"
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", vtmp, "-i", base + ".wav", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", tmp])
    if r.returncode == 0: os.replace(tmp, out); os.remove(vtmp)
