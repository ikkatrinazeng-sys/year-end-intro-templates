"""View-Master style 2026 year-end intro. 1080x1920, 30fps.
素材：python3 render.py out.mp4 --media 素材1 ... 素材12   （视频或照片都行，按 1–12 月顺序；视频可写 clip.mov@2.5）
也兼容旧方式：把 01.jpg ... 12.jpg 放进 ./photos。
Usage: python3 render.py [out.mp4] [--still t1,t2,...] [--media ...]
"""
import math, os, sys, subprocess, random
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from media import Clip
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

W, H, FPS = 1080, 1920, 30
# 每段视频先在转盘中间放大播放 STEP 秒，再飞进自己的格子
F0, STEP = 1.75, 1.20                 # 第一段开始的时刻、每段占的时长
SHIFT = F0 + 12 * STEP + 0.1 - 3.3    # 后面的内容（标题、贴纸、评分）整体往后挪这么多
DUR = 9.0 + SHIFT
def warp(tn):
    """新时间 → 原来的时间线：放大播放阶段原时间线停在 3.3 秒，之后顺延。"""
    return min(tn, 3.3) if tn < 3.3 + SHIFT else tn - SHIFT
NF = int(FPS * DUR)
HERE = os.path.dirname(os.path.abspath(__file__))
random.seed(7); np.random.seed(7)

# Mac 自带字体（原脚本是 Linux 字体路径）
SUP = "/System/Library/Fonts/Supplemental/"
# 法式优雅一点：标题用 Didot 斜体，小字用 Didot，手写感的地方用 Snell Roundhand，中文用宋体
F_SLAB = (SUP + "Didot.ttc", 1)        # Didot Italic
F_MONO = (SUP + "Didot.ttc", 2)        # Didot Bold
F_MONO_R = (SUP + "Didot.ttc", 0)      # Didot Regular
F_SCRIPT = (SUP + "SnellRoundhand.ttc", 0)
F_CJK = (SUP + "Songti.ttc", 6)        # 宋体
F_CJK_R = (SUP + "Songti.ttc", 3)

def font(p, s, idx=None):
    if isinstance(p, tuple):
        p, idx = p
    if p.endswith(".ttc"):
        return ImageFont.truetype(p, s, index=idx or 0)
    if idx is None and p.endswith(".ttc"):
        # pick the SC face
        for i in range(10):
            try:
                f = ImageFont.truetype(p, s, index=i)
                if "SC" in f.getname()[0]:
                    return f
            except Exception:
                break
        return ImageFont.truetype(p, s, index=2)
    return ImageFont.truetype(p, s)

def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def prog(t, a, b): return clamp((t - a) / (b - a))
def ease_out(x): return 1 - (1 - x) ** 3
def ease_inout(x): return 3 * x * x - 2 * x ** 3
def ease_back(x, s=1.7):
    x -= 1
    return x * x * ((s + 1) * x + s) + 1

CX, CY = 540, 960
DISC_R = 478
SLOT_R = 372
SLOT = 132
PAPER = (236, 231, 222)
INK = (38, 30, 30)

# ---------- background ----------
def make_bg():
    s = 4
    w, h = W // s, H // s
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = (xx / w) * 0.75 + (yy / h) * 0.25
    c1 = np.array([214, 96, 58], np.float32)   # warm orange
    c2 = np.array([118, 26, 34], np.float32)   # deep red
    c3 = np.array([58, 40, 44], np.float32)    # smoky right edge
    img = c1 * (1 - t[..., None]) + c2 * t[..., None]
    edge = np.clip((xx / w - 0.62) * 3.0, 0, 1)[..., None]
    img = img * (1 - edge * 0.75) + c3 * edge * 0.75
    im = Image.fromarray(img.clip(0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im, "RGBA")
    # tie-dye-ish blooms
    for _ in range(70):
        x = random.uniform(-20, w * 0.7); y = random.uniform(-20, h + 20)
        r = random.uniform(6, 22)
        col = random.choice([(244, 196, 160, 110), (250, 214, 190, 90), (200, 70, 60, 120), (150, 30, 40, 120)])
        d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=col)
    for _ in range(18):
        x = random.uniform(w * 0.55, w); y = random.uniform(0, h)
        r = random.uniform(10, 40)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(170, 40, 60, 90))
    im = im.filter(ImageFilter.GaussianBlur(6)).resize((W, H), Image.BICUBIC)
    # vertical paper fold line
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle([700, 0, 712, H], fill=(255, 255, 255, 18))
    return im

# ---------- photo slots ----------
MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]
PALETTES = [
    ((40, 70, 110), (190, 210, 230)), ((230, 190, 60), (70, 110, 50)), ((210, 120, 150), (250, 230, 220)),
    ((80, 140, 90), (220, 230, 170)), ((60, 150, 200), (240, 240, 230)), ((240, 150, 60), (90, 40, 60)),
    ((30, 90, 160), (120, 220, 240)), ((250, 200, 120), (200, 80, 60)), ((120, 90, 60), (230, 200, 150)),
    ((180, 60, 40), (250, 180, 90)), ((70, 70, 80), (200, 200, 210)), ((30, 50, 70), (230, 90, 80)),
]

def rounded_mask(sz, rad):
    m = Image.new("L", (sz, sz), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, sz - 1, sz - 1], rad, fill=255)
    return m

def placeholder(i, sz):
    a, b = [np.array(c, np.float32) for c in PALETTES[i]]
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) / sz
    rnd = random.Random(i)
    ang = rnd.uniform(0, math.pi)
    t = np.clip(0.5 + (xx - .5) * math.cos(ang) + (yy - .5) * math.sin(ang), 0, 1)
    img = a * (1 - t[..., None]) + b * t[..., None]
    im = Image.fromarray(img.astype(np.uint8))
    d = ImageDraw.Draw(im, "RGBA")
    for _ in range(5):
        x, y, r = rnd.uniform(0, sz), rnd.uniform(0, sz), rnd.uniform(sz * .1, sz * .35)
        c = tuple(int(v) for v in (b if rnd.random() < .5 else a)) + (110,)
        d.ellipse([x - r, y - r, x + r, y + r], fill=c)
    im = im.filter(ImageFilter.GaussianBlur(sz * 0.05))
    d = ImageDraw.Draw(im, "RGBA")
    f = font(F_SLAB, int(sz * .26))
    d.text((sz / 2, sz / 2), MONTHS[i], font=f, fill=(255, 255, 255, 215), anchor="mm")
    return im

def load_photo(i, sz):
    for ext in ("jpg", "jpeg", "png", "JPG", "PNG"):
        p = os.path.join(HERE, "photos", f"{i+1:02d}.{ext}")
        if os.path.exists(p):
            im = Image.open(p).convert("RGB")
            w, h = im.size; s = min(w, h)
            im = im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
            return im.resize((sz, sz), Image.LANCZOS)
    return placeholder(i, sz)

ARGS = sys.argv[1:]
MEDIA = []
if "--media" in ARGS:
    k = ARGS.index("--media"); MEDIA = ARGS[k + 1:]; ARGS = ARGS[:k]
BIG = 600                              # 中间放大播放时的边长
def slot_t0(i): return F0 + i * STEP
CLIPS = [Clip(MEDIA[i], BIG, BIG, DUR - slot_t0(i) + 0.2, f"dial{i + 1}") if i < len(MEDIA) else None for i in range(12)]

def make_slot(i, ph=None):
    sz = SLOT
    if ph is None:
        ph = load_photo(i, sz - 14)
    if ph.size != (sz - 14, sz - 14):
        ph = ph.resize((sz - 14, sz - 14), Image.LANCZOS)   # 不加任何调色
    card = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    frame = Image.new("RGBA", (sz, sz), (28, 24, 24, 255))
    card.paste(frame, (0, 0), rounded_mask(sz, 30))
    card.paste(ph, (7, 7), rounded_mask(sz - 14, 24))
    # glossy highlight
    hl = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    ImageDraw.Draw(hl).polygon([(10, 10), (sz * .55, 10), (10, sz * .5)], fill=(255, 255, 255, 34))
    card = Image.alpha_composite(card, hl)
    return card

# ---------- disc ----------
def ang_of(k, n=12, off=15):
    return math.radians(-90 + off + k * 360 / n)

def make_disc_base():
    S = DISC_R * 2 + 40
    c = S / 2
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    # shadow
    sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - DISC_R + 6, c - DISC_R + 16, c + DISC_R + 6, c + DISC_R + 16], fill=(20, 5, 5, 150))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(14)))
    disc = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(disc).ellipse([c - DISC_R, c - DISC_R, c + DISC_R, c + DISC_R], fill=PAPER + (255,))
    # paper fibre noise
    n = np.zeros((S, S), np.int16)   # 不加纸纹噪点
    a = np.asarray(disc).astype(np.int16)
    a[..., :3] = np.clip(a[..., :3] + n[..., None], 0, 255)
    disc = Image.fromarray(a.astype(np.uint8))
    im = Image.alpha_composite(im, disc)
    d = ImageDraw.Draw(im)
    d.ellipse([c - DISC_R + 10, c - DISC_R + 10, c + DISC_R - 10, c + DISC_R - 10], outline=(214, 207, 196, 255), width=2)
    return im

def make_ring_static():
    """notches + numbers, drawn in disc space (rotates with disc)."""
    S = DISC_R * 2 + 40
    c = S / 2
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    fnum = font(F_MONO_R, 28)
    for k in range(12):
        g = ang_of(k) + math.radians(15)  # gap between slots
        # rim notch
        nw, nh = 34, 20
        notch = Image.new("RGBA", (nw, nh), (0, 0, 0, 0))
        ImageDraw.Draw(notch).rounded_rectangle([0, 0, nw - 1, nh - 1], 4, fill=(74, 46, 44, 255))
        notch = notch.rotate(-math.degrees(g) - 90, expand=True, resample=Image.BICUBIC)
        x, y = c + (DISC_R - 20) * math.cos(g), c + (DISC_R - 20) * math.sin(g)
        im.alpha_composite(notch, (int(x - notch.width / 2), int(y - notch.height / 2)))
        # month number in the gap, a bit inside
        if k % 3 != 2:
            continue
    for k in range(12):
        g = ang_of(k) + math.radians(15)
        if k in (11, 5):  # top & bottom gaps keep the arrows clean
            continue
        t = Image.new("RGBA", (70, 40), (0, 0, 0, 0))
        ImageDraw.Draw(t).text((35, 20), str((k + 1) % 12 + 1), font=fnum, fill=INK + (255,), anchor="mm")
        t = t.rotate(-math.degrees(g) - 90, expand=True, resample=Image.BICUBIC)
        x, y = c + 410 * math.cos(g), c + 410 * math.sin(g)
        im.alpha_composite(t, (int(x - t.width / 2), int(y - t.height / 2)))
    return im

# ---------- center text ----------
def text_img(txt, f, fill=INK, spacing=0):
    if spacing:
        txt = (" " * spacing).join(list(txt))
    bb = f.getbbox(txt)
    im = Image.new("RGBA", (bb[2] - bb[0] + 8, bb[3] - bb[1] + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((4 - bb[0], 4 - bb[1]), txt, font=f, fill=fill + (255,))
    return im

def arrow_img(up=True):
    im = Image.new("RGBA", (30, 62), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([13, 18, 17, 61], fill=INK)
    d.polygon([(15, 0), (1, 22), (29, 22)], fill=INK)
    return im if up else im.transpose(Image.FLIP_TOP_BOTTOM)

def red_dot(r=26):
    s = r * 2 + 4
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse([2, 2, s - 2, s - 2], fill=(214, 92, 70, 255))
    d.ellipse([s * .25, s * .2, s * .55, s * .45], fill=(240, 150, 120, 200))
    return im

def center_items():
    items = []  # (img, cx, cy, t0)
    items.append((text_img("A YEAR BY ME", font(F_MONO_R, 21), spacing=2), CX, CY - 184, 3.55))
    items.append((text_img("My 2026", font(F_SLAB, 116)), CX, CY - 112, 3.75))  # stamp
    items.append((text_img("IT ALL STARTED IN PARIS, ON NEW YEAR'S EVE", font(F_MONO_R, 15), spacing=1), CX, CY - 40, 4.05))
    items.append((text_img("我 的 年 度 总 结", font(F_CJK, 36)), CX, CY + 6, 4.15))
    items.append((text_img("Vol. 26", font(F_SLAB, 34)), CX - 112, CY + 62, 4.3))
    items.append((red_dot(20), CX, CY + 62, 4.3))
    items.append((text_img("12 mois", font(F_SLAB, 34)), CX + 112, CY + 62, 4.3))
    items.append((text_img("STARRING", font(F_MONO_R, 20), spacing=3), CX, CY + 118, 4.5))
    items.append((text_img("Paris  ·  café crème", font(F_SLAB, 30)), CX, CY + 154, 4.6))
    items.append((text_img("fireworks at midnight", font(F_SLAB, 30)), CX, CY + 190, 4.7))
    return items

# ---------- stickers ----------
def sticker_label():
    w, h = 250, 150
    im = Image.new("RGBA", (w + 20, h + 20), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([10, 10, w + 10, h + 10], 10, fill=(250, 246, 236, 255))
    d.rounded_rectangle([20, 20, w, h], 4, outline=(110, 30, 38, 255), width=2)
    d.rounded_rectangle([26, 26, w - 6, h - 6], 2, outline=(110, 30, 38, 255), width=1)
    d.text((w / 2 + 10, h / 2 - 14), "Year in", font=font(F_SLAB, 46), fill=(110, 30, 38), anchor="mm")
    d.text((w / 2 + 10, h / 2 + 34), "REVIEW", font=font(F_MONO_R, 30), fill=(110, 30, 38), anchor="mm")
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sh.paste((0, 0, 0, 90), (0, 0), im.split()[3])
    out = Image.new("RGBA", (im.width + 16, im.height + 16), (0, 0, 0, 0))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)), (8, 12))
    out.alpha_composite(im, (0, 0))
    return out

def sticker_burst():
    s = 300
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    def star(r1, r2, n=11):
        pts = []
        for k in range(n * 2):
            r = r1 if k % 2 == 0 else r2
            a = math.pi * k / n - math.pi / 2
            pts.append((s / 2 + r * math.cos(a) * (1 + 0.06 * math.sin(k * 2.3)), s / 2 + r * math.sin(a)))
        return pts
    d.ellipse([s / 2 - 118, s / 2 - 118, s / 2 + 118, s / 2 + 118], fill=(250, 246, 236, 255))
    d.ellipse([s / 2 - 106, s / 2 - 106, s / 2 + 106, s / 2 + 106], fill=(110, 30, 38, 255))
    d.ellipse([s / 2 - 96, s / 2 - 96, s / 2 + 96, s / 2 + 96], outline=(250, 246, 236, 255), width=1)
    d.text((s / 2, s / 2 - 16), "Bonne", font=font(F_SCRIPT, 54), fill=(250, 246, 236), anchor="mm")
    d.text((s / 2, s / 2 + 34), "année", font=font(F_SCRIPT, 54), fill=(250, 246, 236), anchor="mm")
    out = Image.new("RGBA", (s + 20, s + 20), (0, 0, 0, 0))
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0)); sh.paste((0, 0, 0, 90), (0, 0), im.split()[3])
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5)), (8, 12))
    out.alpha_composite(im)
    return out

# ---------- prebuild ----------
print("building assets...")
BG = make_bg()
DISC = make_disc_base()
RING = make_ring_static()
SLOTS = [make_slot(i, CLIPS[i].at(0) if CLIPS[i] else None) for i in range(12)]
SLOTS_ROT = [s.rotate(-math.degrees(ang_of(i)) - 90, expand=True, resample=Image.BICUBIC) for i, s in enumerate(SLOTS)]
CENTER = center_items()
ARROW_UP, ARROW_DN = arrow_img(True), arrow_img(False)
ST_LABEL, ST_BURST = sticker_label(), sticker_burst()
GRAIN = [((np.random.rand(H // 2, W // 2, 3) - 0.5) * 46).astype(np.int16) for _ in range(6)]
F_SMALL = font(F_SCRIPT, 44)
F_RATE = font(F_SLAB, 40)
def big_card(i, k):
    """中间放大播放用的卡片：白边 + 圆角。"""
    ph = CLIPS[i].at(k) if CLIPS[i] else load_photo(i, BIG)
    card = Image.new("RGBA", (BIG + 28, BIG + 28), (0, 0, 0, 0))
    card.paste(Image.new("RGBA", card.size, (250, 246, 236, 255)), (0, 0), rounded_mask(BIG + 28, 44))
    card.paste(ph, (14, 14), rounded_mask(BIG, 34))
    return card

def paste_c(canvas, im, x, y, alpha=1.0, scale=1.0, rot=0.0):
    if scale <= 0.01 or alpha <= 0.01:
        return
    if scale != 1.0:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BICUBIC)
    if rot:
        im = im.rotate(rot, expand=True, resample=Image.BICUBIC)
    if alpha < 1:
        a = im.split()[3].point(lambda v: int(v * alpha))
        im = im.copy(); im.putalpha(a)
    canvas.alpha_composite(im, (int(x - im.width / 2), int(y - im.height / 2)))

CLICKS = [5.9, 6.7, 7.5]  # view-master advance
def ring_angle(t):
    a = 0.0
    for c in CLICKS:
        p = prog(t, c, c + 0.28)
        a += 30 * ease_back(p, 2.2) if p > 0 else 0
    return a

def shake(t):
    s = 0.0
    for c in [5.05, 5.35] + [x + 0.2 for x in CLICKS]:
        if c <= t < c + 0.18:
            s = 9 * (1 - (t - c) / 0.18)
    return s

def frame(fi):
    tn = fi / FPS          # 真实时间
    t = warp(tn)           # 原时间线上的时间（标题、贴纸等都按它走）
    cv = BG.copy().convert("RGBA")
    # light leak sweep
    leak = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    lx = -300 + 1700 * prog(t, 0, 9)
    li = 0.35 + 0.25 * math.sin(t * 2.1)
    if t > 8.3:
        li += 1.6 * prog(t, 8.3, 9.0)
    ImageDraw.Draw(leak).ellipse([lx - 420, -200, lx + 420, 900], fill=(255, 190, 120, int(clamp(li) * 120)))
    cv = Image.alpha_composite(cv, leak.filter(ImageFilter.GaussianBlur(120)) if fi % 1 == 0 else leak)

    # top-left credit
    d = ImageDraw.Draw(cv)
    ca = prog(t, 0.6, 1.4)
    if ca > 0:
        d.text((86, 140), "a recap by me", font=F_SMALL, fill=(255, 225, 205, int(200 * ca)))

    # disc entry
    pe = ease_out(prog(t, 0.35, 1.7))
    dy = (1 - pe) * 1400
    spin = (1 - pe) * -220
    ra = ring_angle(t)
    layer = DISC.copy()
    ring = RING.copy()
    c = layer.width / 2
    for i in range(12):
        t0 = slot_t0(i)
        land = t0 + STEP                      # 飞进格子的时刻
        p = prog(tn, land - 0.04, land + 0.26)
        if p <= 0:
            continue
        sc = ease_back(p, 2.6)
        g = ang_of(i)
        x, y = c + SLOT_R * math.cos(g), c + SLOT_R * math.sin(g)
        # 画面始终摆正：抵消转盘自身的旋转（转盘转，小窗里的画面不跟着倒）
        base = make_slot(i, CLIPS[i].at(int(round((tn - t0) * FPS)))) if CLIPS[i] and CLIPS[i].still is None else SLOTS[i]
        sl = base.rotate(2 * spin + ra, expand=True, resample=Image.BICUBIC)
        paste_c(ring, sl, x, y, alpha=min(1, p * 3), scale=sc)
    ring = ring.rotate(-(spin + ra), resample=Image.BICUBIC)
    layer = Image.alpha_composite(layer, ring)
    # arrows (fixed on disc)
    pa = prog(t, 3.3, 3.6)
    if pa > 0:
        paste_c(layer, ARROW_UP, c, c - 252, alpha=pa)
        paste_c(layer, ARROW_DN, c, c + 252, alpha=pa)
    if spin:
        layer = layer.rotate(-spin, resample=Image.BICUBIC)
    sk = shake(t)
    ox = random.uniform(-sk, sk); oy = random.uniform(-sk, sk)
    cv.alpha_composite(layer, (int(CX - c + ox), int(CY - c + dy + oy)))

    # 每段视频先在转盘中间放大播放，再缩小飞进格子
    for i in range(12):
        t0 = slot_t0(i); land = t0 + STEP
        if not (t0 <= tn < land):
            continue
        card = big_card(i, int(round((tn - t0) * FPS)))
        q = ease_inout(prog(tn, land - 0.15, land))            # 0 = 在中间，1 = 到格子
        g = ang_of(i)
        sx, sy = CX + SLOT_R * math.cos(g), CY + SLOT_R * math.sin(g)
        sc = ease_back(prog(tn, t0, t0 + 0.14), 2.0) * (1 - q) + (SLOT / card.width) * q
        paste_c(cv, card, CX + (sx - CX) * q + ox, CY + dy + (sy - CY) * q + oy, alpha=1, scale=sc,
                rot=(-3 if i % 2 else 3) * (1 - q))

    # center text
    for k, (im, x, y, t0) in enumerate(CENTER):
        p = prog(t, t0, t0 + 0.35)
        if p <= 0:
            continue
        if k == 1:  # stamp
            sc = 1.6 - 0.6 * ease_out(p)
            paste_c(cv, im, x + ox, y + dy + oy, alpha=min(1, p * 2), scale=sc)
        else:
            paste_c(cv, im, x + ox, y + dy + oy + (1 - ease_out(p)) * 14, alpha=p)

    # stickers slap on
    p1 = prog(t, 4.9, 5.15)
    if p1 > 0:
        paste_c(cv, ST_LABEL, 850 + ox, 560 + oy, alpha=1, scale=2.2 - 1.2 * ease_out(p1), rot=-12 + 10 * (1 - p1))
    p2 = prog(t, 5.2, 5.45)
    if p2 > 0:
        paste_c(cv, ST_BURST, 240 + ox, 1350 + oy, alpha=1, scale=2.2 - 1.2 * ease_out(p2), rot=8 - 14 * (1 - p2))

    # bottom typewriter rating
    full = "I RATED THIS YEAR:"
    n = int(len(full) * prog(t, 5.8, 6.9))
    d = ImageDraw.Draw(cv)
    if n > 0:
        d.text((560, 1612), full[:n], font=F_RATE, fill=(255, 228, 210, 230), anchor="rm")
    for s in range(5):
        ps = prog(t, 6.95 + s * 0.2, 7.1 + s * 0.2)
        if ps > 0:
            filled = s < 4
            draw_star(cv, 610 + s * 64, 1610, 24 * ease_back(ps, 3), filled)

    # grain + flicker
    arr = np.asarray(cv.convert("RGB")).astype(np.int16)
    g = 0      # 不加胶片噪点
    fl = 1.0   # 也不加亮度闪烁
    fade = ease_out(prog(t, 0, 0.6))
    arr = (arr * fl + g) * fade
    # end flash to white
    wf = ease_inout(prog(t, 8.55, 9.0))   # t 是原时间线，片尾闪白照旧
    arr = arr * (1 - wf) + 255 * wf
    return arr.clip(0, 255).astype(np.uint8)

def draw_star(cv, x, y, r, filled):
    if r <= 0.5:
        return
    d = ImageDraw.Draw(cv)
    pts = []
    for k in range(10):
        rr = r if k % 2 == 0 else r * 0.45
        a = math.pi * k / 5 - math.pi / 2
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    if filled:
        d.polygon(pts, fill=(255, 225, 200))
    else:
        d.polygon(pts, outline=(255, 225, 200), width=3)

if __name__ == "__main__":
    args = ARGS
    if "--still" in args:
        ts = [float(x) for x in args[args.index("--still") + 1].split(",")]
        for t in ts:
            Image.fromarray(frame(int(round(t * FPS)))).save(os.path.join(HERE, f"still_{t:.1f}.jpg"), quality=90)
        sys.exit()
    out = args[0] if args else os.path.join(HERE, "out.mp4")
    tmp = out[:-4] + ".tmp.mp4"
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "18", "-preset", "veryfast",
                          "-pix_fmt", "yuv420p", "-movflags", "+faststart", tmp], stdin=subprocess.PIPE)
    for fi in range(NF):
        p.stdin.write(frame(fi).tobytes())
        if fi % 30 == 0:
            print("frame", fi, flush=True)
    p.stdin.close()
    if p.wait() == 0:
        os.replace(tmp, out)
        print("done", out)
