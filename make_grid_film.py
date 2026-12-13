"""把「01 云端十二宫格」网页的「年度点亮」录成一段竖版视频：输出/00_云端十二宫格.mp4
逐帧渲染（不是录屏），格子里放的是 make_grid_videos.py 里 PICKS 选的那 12 段视频。
用法：.venv/bin/python make_grid_film.py"""
import os, subprocess, sys, wave
import numpy as np
from playwright.sync_api import sync_playwright
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from media import Clip, FPS
from make_grid_videos import picks, PAGE, find

OUT = os.path.join(HERE, "输出", "00_云端十二宫格.mp4")
TMP = os.path.join(HERE, ".frames", "gridfilm"); os.makedirs(TMP, exist_ok=True)
SILENT = os.path.join(TMP, "silent.mp4")
SKIP = 3.0                      # 网页的 3-2-1 倒计时不要
GAPS = [0.62 if i < 2 else 0.64 if i > 8 else 0.52 for i in range(12)]   # 和网页里点亮每一格的间隔一致
SHOW = 1.1 + sum(GAPS) + 0.7 + 3.6 + 1.3
N = int(SHOW * FPS)
SR = 48000
SCALE = [523.25, 587.33, 659.25, 698.46, 783.99, 880, 987.77, 1046.5, 1174.66, 1318.51, 1396.91, 1567.98]


def chimes(log):
    """八音盒：和网页里的声音同一套音高和时间点。"""
    a = np.zeros(int((SHOW + 0.5) * SR))
    def hit(t, f, vol):
        for k, v, d in ((1, 1, 2.2), (4.01, .18, .7), (2, .12, .7)):
            n = int(2.4 * SR); x = np.arange(n) / SR
            y = np.sin(2 * np.pi * f * k * x) * vol * v * np.exp(-x * 9.2 / d) * np.minimum(1, x / .006)
            i = int(t * SR); m = min(n, len(a) - i)
            if m > 0: a[i:i + m] += y[:m]
    for n, (t, f) in enumerate(log[::3]):   # 网页每敲一下开 3 个振荡器，取第一个（基音）的时间和音高
        hit(t, f, .32 if n < 12 else .22)
    wet = np.zeros_like(a)
    for d, g in ((.11, .28), (.23, .2), (.37, .13), (.53, .08)):
        s = int(d * SR); wet[s:] += a[:-s] * g
    a = (a + wet) * .55
    f = int(.5 * SR); a[-f:] *= np.linspace(1, 0, f)
    p = os.path.join(TMP, "chimes.wav")
    with wave.open(p, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype("<i2").tobytes())
    return p


def main():
    clips = [Clip(find(name) + name[len(name.split("@")[0]):], 360, 360, SHOW, f"gridv{i + 1}") for i, (name, _, _) in enumerate(picks())]
    ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-", "-vf", f"fade=t=out:st={SHOW - .45:.2f}:d=0.45", "-c:v", "libx264", "-crf", "17", "-preset", "medium",
                           "-pix_fmt", "yuv420p", SILENT], stdin=subprocess.PIPE)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        pg = b.new_page(viewport={"width": 540, "height": 960}, device_scale_factor=2)
        pg.add_init_script("""try{localStorage.clear()}catch(e){}
            window.__osc = []; const st = OscillatorNode.prototype.start;
            OscillatorNode.prototype.start = function (t) { __osc.push([performance.now() + ((t || 0) - this.context.currentTime) * 1000, this.frequency.value]); return st.apply(this, arguments); };""")
        pg.goto("file://" + os.path.join(PAGE, "index.html")); pg.wait_for_timeout(1500)
        pg.evaluate("""() => { document.querySelectorAll('video').forEach(v => v.remove());
            document.head.insertAdjacentHTML('beforeend', '<style>.cell.empty .card{-webkit-backdrop-filter:none!important;backdrop-filter:none!important;background:rgba(255,255,255,.36)!important}</style>');
            window.__imgs = [...document.querySelectorAll('#grid .cell')].slice(0, 12).map(c => c.querySelector('.photo img'));
            window.__set = srcs => Promise.all(srcs.map((s, i) => { __imgs[i].src = s; return __imgs[i].decode().catch(() => {}); })); }""")
        c = pg.context.new_cdp_session(pg)
        c.send("Emulation.setVirtualTimePolicy", {"policy": "pause"})
        pg.evaluate("document.querySelector('#clean').click(); 0")
        def step(ms):
            done = []
            c.once("Emulation.virtualTimeBudgetExpired", lambda e: done.append(1))
            c.send("Emulation.setVirtualTimePolicy", {"policy": "advance", "budget": ms})
            while not done: c.send("Runtime.evaluate", {"expression": "0"})
        t0 = pg.evaluate("performance.now()")
        def goto(ms):   # 截图本身会让网页时间走一点，所以每帧都按网页自己的时钟对齐
            d = t0 + ms - pg.evaluate("performance.now()")
            if d > 0.5: step(d)
            return d
        for k in range(N):
            d = goto(SKIP * 1000 + k * 1000 / FPS)
            pg.evaluate("s => __set(s)", ["file://" + cl.path(k % cl.n) for cl in clips])
            ff.stdin.write(pg.screenshot(type="jpeg", quality=95))
            if d < -5: print("慢了", k, round(d), flush=True)
            if k % 60 == 0: print("frame", k, "/", N, flush=True)
        log = [[(t - t0) / 1000 - SKIP, f] for t, f in pg.evaluate("__osc")]
        b.close()
    ff.stdin.close(); ff.wait()
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", SILENT, "-i", chimes(log), "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                    "-shortest", "-movflags", "+faststart", OUT], check=True)
    print("敲击时间：", [round(t, 2) for t, _ in log[::3]])
    print("完成：", OUT)


if __name__ == "__main__":
    main()
