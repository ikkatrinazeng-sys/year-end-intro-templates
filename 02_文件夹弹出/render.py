"""把 index.html 逐帧渲染成 1080×1920 / 30fps 的 mp4（带音效）。
用法：python3 render.py out.mp4 [--media 素材1 ... 素材24]
24 个位置：6 个文件夹 × 每个 4 张，顺序是第 1 个文件夹的 4 张、第 2 个文件夹的 4 张……
视频从那张照片飞出来的时刻开始播放，不够长就停在最后一帧；素材少于 24 个时，没给的位置保持彩色占位。
"""
import base64, os, subprocess, sys
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from media import Clip, FPS

args = sys.argv[1:]
media = args[args.index("--media") + 1:] if "--media" in args else []
args = args[:args.index("--media")] if "--media" in args else args
out = os.path.abspath(args[0] if args else os.path.join(HERE, "out.mp4"))
DUR = 8.4
N = int(DUR * FPS)
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=CHROME if os.path.exists(CHROME) else None)
    pg = b.new_page(viewport={"width": 1080, "height": 1920})
    pg.goto("file://" + os.path.join(HERE, "index.html") + "#render")
    pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(500)
    starts = pg.evaluate("window.SLOT_T")
    clips = []
    for k, spec in enumerate(media[:24]):
        c = Clip(spec, 360, 464, DUR - starts[k] + 0.2, f"boards{k + 1}")   # 2 倍分辨率
        if c.still is not None:
            os.makedirs(os.path.join(os.path.dirname(HERE), ".frames"), exist_ok=True)
            f = os.path.join(os.path.dirname(HERE), ".frames", f"boards{k + 1}_still.jpg"); c.still.save(f, quality=92)
        clips.append((k, starts[k], c))
    # 每个位置放一个 <img>，去掉 "photo n" 字样
    pg.evaluate("""(n)=>{const ph=[...document.querySelectorAll('.ph')];for(let k=0;k<n;k++){const p=ph[k];
        p.querySelector('.lbl')?.remove();const im=document.createElement('img');im.className='media';p.appendChild(im)}}""", len(clips))
    for k, st, c in clips:
        if c.still is not None:
            f = os.path.join(os.path.dirname(HERE), ".frames", f"boards{k + 1}_still.jpg")
            pg.evaluate("""async ([k,f])=>{const e=document.querySelectorAll('.ph')[k].querySelector('img.media');e.src='file://'+f;await e.decode()}""", [k, f])

    tmp = out[:-4] + ".v.tmp.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
                           "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for i in range(N):
        t = i / FPS
        upd = [[k, c.path(int(round((t - st) * FPS)))] for k, st, c in clips if c.still is None]
        pg.evaluate("""async ([t,u])=>{seek(t);const ph=document.querySelectorAll('.ph');
            await Promise.all(u.map(([k,f])=>{const e=ph[k].querySelector('img.media');if(e.dataset.f===f)return null;
              e.dataset.f=f;e.src='file://'+f;return e.decode().catch(()=>{})}))}""", [t, upd])
        ff.stdin.write(pg.screenshot(type="jpeg", quality=92))
    ff.stdin.close(); ff.wait()
    wav = out[:-4] + ".wav"
    open(wav, "wb").write(base64.b64decode(pg.evaluate("renderAudio()")))
    b.close()

r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out])
if r.returncode == 0:
    os.remove(tmp); os.remove(wav); print("done", out)
