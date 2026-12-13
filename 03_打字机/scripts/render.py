"""逐帧渲染 v2.html → out/video_tmp.mp4，并导出音效时间点 out/sfx.json。

用视频/照片替换 9 个照片位（按编号顺序：1a 1b 1c 1d 2 3 4 5 6）：
  python3 scripts/render.py --media a.mov b.mov c.mov@2 ...
1a–1d：绿色卡片宝丽来里的春夏秋冬；2：右侧前面那张；3：右侧后面那张（复古网点）；4/5/6：中间三张拍立得。
视频从该位置出现时开始播放，不够长就停在最后一帧。不给 --media 时用 assets/ 里的占位图。
原来的照片版脚本备份在 scripts/render_photo_backup.py。
"""
import json, os, subprocess, sys, time
from playwright.sync_api import sync_playwright

FPS = 30
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HUB = os.path.dirname(ROOT)   # 共用的 media.py 在这里
sys.path.insert(0, HUB)

args = sys.argv[1:]
media = args[args.index("--media") + 1:] if "--media" in args else []
# (编号, 选择器, 出现时刻在 T 里的名字)
SLOTS = [("1a", "#s1a", "pol"), ("1b", "#s1b", "sw0"), ("1c", "#s1c", "sw1"), ("1d", "#s1d", "sw2"),
         ("2", "#col1 img", "col1"), ("3", "#col2 img", "col2"),
         ("4", "#m1 .photo img", "m1"), ("5", "#m2 .photo img", "m2"), ("6", "#m3 .photo img", "m3")]

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
os.chdir(ROOT)
os.makedirs("out", exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME if os.path.exists(CHROME) else None)
    pg = b.new_page(viewport={'width': 1080, 'height': 1920})
    pg.goto('file://' + os.path.abspath('v2.html')); pg.wait_for_function('window.READY'); pg.wait_for_timeout(800)
    T = pg.evaluate('T'); sfx = pg.evaluate('SFX'); DUR = T['end'] + 0.3; N = int(DUR * FPS)
    json.dump({'T': T, 'sfx': sfx, 'dur': DUR}, open('out/sfx.json', 'w'))

    clips = []
    if media:
        from media import Clip
        for k, (num, sel, key) in enumerate(SLOTS[:len(media)]):
            t0 = T['sw'][int(key[2])] if key.startswith('sw') else T[key]
            w, h = pg.evaluate(f'(()=>{{const e=document.querySelector("{sel}");return [e.offsetWidth,e.offsetHeight]}})()')
            clip = Clip(media[k], w * 2, h * 2, DUR - t0 + 0.2, f"typewriter{num}")   # 2 倍分辨率，放大也清楚
            if clip.still is not None:   # 照片：存一张 jpg 直接用
                os.makedirs(os.path.join(HUB, ".frames"), exist_ok=True)
                still = os.path.join(HUB, ".frames", f"typewriter{num}_still.jpg"); clip.still.save(still, quality=92)
                pg.evaluate(f'(async()=>{{const e=document.querySelector("{sel}");e.src="file://{still}";await e.decode()}})()')
            clips.append((sel, t0, clip))

    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', str(FPS), '-c:v', 'mjpeg', '-i', '-',
                           '-c:v', 'libx264', '-crf', '18', '-preset', 'veryfast', '-pix_fmt', 'yuv420p', 'out/video_tmp.mp4'], stdin=subprocess.PIPE)
    t0 = time.time()
    for i in range(N):
        t = i / FPS
        pg.evaluate(f'render({t})')
        upd = [[sel, c.path(int(round((t - st) * FPS)))] for sel, st, c in clips if c.still is None]
        if upd:   # 换上这一帧的视频画面，等图片解码完再截图
            pg.evaluate('''async (u)=>{await Promise.all(u.map(([s,f])=>{const e=document.querySelector(s);
                 if(e.dataset.f===f)return null;e.dataset.f=f;e.src='file://'+f;return e.decode().catch(()=>{})}))}''', upd)
        ff.stdin.write(pg.screenshot(type='jpeg', quality=92))
    ff.stdin.close(); print(ff.wait(), N, round(time.time() - t0))
    b.close()
