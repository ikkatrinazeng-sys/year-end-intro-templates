"""转盘片头的音效：转盘转进来、每段落进格子、标题出现、贴纸盖章、打字、五颗星、收尾。
用法：python sfx.py 输出.wav   （时间点从 render.py 里的 F0 / STEP 算出来）"""
import os, re, sys, wave
import numpy as np
SR = 48000
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "render.py"), encoding="utf-8").read()
F0, STEP = map(float, re.search(r"^F0, STEP = ([\d.]+), ([\d.]+)", src, re.M).groups())
SHIFT = F0 + 12 * STEP + 0.1 - 3.3
DUR = 9.0 + SHIFT
rng = np.random.default_rng(7)
a = np.zeros(int(DUR * SR) + SR)

def put(y, t, g=1.0):
    i = int(t * SR); m = min(len(y), len(a) - i)
    if m > 0 and i >= 0: a[i:i + m] += y[:m] * g

def smooth(x, n): return np.convolve(x, np.ones(n) / n, mode="same")
def whoosh(d, bright=30):
    x = rng.standard_normal(int(d * SR)); x = smooth(x, bright) - smooth(x, bright * 8)
    return x * np.sin(np.linspace(0, np.pi, len(x))) ** 2 * 2.2
def tick(f=2400, d=0.05):
    x = np.arange(int(d * SR)) / SR
    return (np.sin(2 * np.pi * f * x) * .5 + rng.standard_normal(len(x)) * .35) * np.exp(-x * 90)
def thunk():
    x = np.arange(int(.3 * SR)) / SR
    return np.sin(2 * np.pi * (95 - 80 * x) * x) * np.exp(-x * 16) + smooth(rng.standard_normal(len(x)), 12) * np.exp(-x * 60) * 1.5
def bell(f, d=1.6, soft=1.0):
    x = np.arange(int(d * SR)) / SR
    return sum(np.sin(2 * np.pi * f * k * x) * v * np.exp(-x * 5 * (1 + (k > 1))) for k, v in ((1, 1), (2.01, .22 * soft), (3.98, .1 * soft))) * np.minimum(1, x / .004)
def pad(freqs, d):
    x = np.arange(int(d * SR)) / SR
    env = np.minimum(1, x / 1.2) * np.minimum(1, (d - x) / 1.0)
    return sum(np.sin(2 * np.pi * f * x + i) * (1 + .15 * np.sin(2 * np.pi * .3 * x + i)) for i, f in enumerate(freqs)) / len(freqs) * env

put(whoosh(1.4, 40), 0.3, .55)                                   # 转盘转进来
for i in range(12):
    put(whoosh(0.22, 14), F0 + (i + 1) * STEP - 0.2, .28)        # 每段飞进格子
    put(tick(1800 + i * 40), F0 + (i + 1) * STEP - 0.02, .35)
E = SHIFT                                                        # 之后的时间 = 原时间线 + SHIFT
put(pad([261.63, 329.63, 392.0, 493.88], DUR - (3.2 + E)), 3.2 + E, .16)   # 结尾垫一层很轻的和声，不会干
for k, f in enumerate((783.99, 987.77, 1174.66, 1567.98)):       # 标题出现：一串轻铃
    put(bell(f), 3.3 + E + k * .11, .22)
put(whoosh(.2, 12), 4.82 + E, .4); put(thunk(), 4.98 + E, .8)    # 两枚贴纸盖上去
put(whoosh(.2, 12), 5.12 + E, .4); put(thunk(), 5.28 + E, .7)
for k in range(18):                                              # 打字
    put(tick(2600 + rng.integers(-300, 300), .04), 5.8 + E + k * 1.1 / 18, .4)
for s, f in enumerate((1046.5, 1174.66, 1318.51, 1567.98, 1760.0)):   # 五颗星
    put(bell(f, 1.2, .6), 6.97 + E + s * .2, .3 if s < 4 else .18)
put(whoosh(.7, 50), 8.4 + E, .5)                                 # 收尾
a = np.tanh(a[:int(DUR * SR)] * 1.6) * .9
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((a * 32767).astype("<i2").tobytes())
