"""给「01 云端十二宫格」网页准备 12 个月的小视频（480×480，约 4 秒，带原声），放进它的 assets/videos/。
用法：.venv/bin/python make_grid_videos.py
想换某个月的视频：改下面的 PICKS（文件名在「素材」或「素材/备用」里找），再跑一次。"""
import base64, json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from media import Clip, FPS
from make_all import audio_stream

PAGE = os.path.join(HERE, "05_云端十二宫格")
OUT = os.path.join(PAGE, "assets", "videos")
SECONDS = 4.0
# (文件名, 这个月的一句话, 贴纸)   贴纸可选：cloud bow coffee star snowflake heart strawberry
PICKS = [   # 换成你自己的文件名；文件找不到时会自动从「素材」里均匀挑 12 段
    ("01.mp4", "一月的一句话", "star"), ("02.mp4", "二月的一句话", "heart"), ("03.mp4", "三月的一句话", "snowflake"),
    ("04.mp4", "四月的一句话", "bow"), ("05.mp4", "五月的一句话", "cloud"), ("06.mp4", "六月的一句话", "star"),
    ("07.mp4", "七月的一句话", "heart"), ("08.mp4", "八月的一句话", "strawberry"), ("09.mp4", "九月的一句话", "cloud"),
    ("10.mp4", "十月的一句话", "bow"), ("11.mp4", "十一月的一句话", "snowflake"), ("12.mp4", "十二月的一句话", "coffee"),
]
def picks():
    """PICKS 里的文件都在就用它；否则（比如换了一批素材）从「素材」里均匀挑 12 段。"""
    root = os.path.join(HERE, "素材")
    have = lambda n: any(os.path.exists(os.path.join(d, n.split("@")[0])) for d in (root, os.path.join(root, "备用")))
    if all(have(n) for n, _, _ in PICKS):
        return PICKS
    from media import list_pool, VIDEO_EXT
    pool = [os.path.basename(p) for p in list_pool(root) if p.lower().endswith(VIDEO_EXT)]
    if not pool:
        sys.exit("「素材」文件夹里没有视频")
    return [(pool[i * len(pool) // 12], f"{i + 1} 月的一个片段", PICKS[i][2]) for i in range(12)]


def find(name):
    name = name.split("@")[0]
    src = next((p for p in (os.path.join(HERE, "素材", name), os.path.join(HERE, "素材", "备用", name)) if os.path.exists(p)), None)
    if not src: sys.exit(f"找不到：{name}")
    return src


def main():
    os.makedirs(OUT, exist_ok=True)
    os.environ["CLIP_LOG"] = os.path.join(HERE, ".frames", "clips_grid.jsonl")   # media.Clip 会把每段的起点记在这里
    os.makedirs(os.path.dirname(os.environ["CLIP_LOG"]), exist_ok=True)
    meta = {}
    for i, (name, note, sticker) in enumerate(picks()):
        src = find(name)
        c = Clip(src + name[len(name.split("@")[0]):], 480, 480, SECONDS, f"grid{i + 1}")
        off = json.loads(open(os.environ["CLIP_LOG"], encoding="utf-8").read().strip().splitlines()[-1])["off"]
        mp4 = os.path.join(OUT, f"m{i + 1:02d}.mp4")
        cmd = ["ffmpeg", "-y", "-v", "error", "-framerate", str(FPS), "-i", os.path.join(c.dir, "%04d.jpg")]
        ai = audio_stream(src)
        if ai is not None:
            cmd += ["-ss", str(off), "-t", str(c.n / FPS), "-i", src, "-map", "0:v", "-map", f"1:{ai}", "-c:a", "aac", "-b:a", "96k",
                    "-af", f"afade=t=in:d=0.15,afade=t=out:st={c.n / FPS - 0.3:.2f}:d=0.3"]
        cmd += ["-c:v", "libx264", "-crf", "25", "-preset", "slow", "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-shortest", mp4]
        subprocess.run(cmd, check=True)
        poster = os.path.join(OUT, f"m{i + 1:02d}.jpg"); c.at(0).save(poster, quality=82)
        meta[i] = {"mp4": f"assets/videos/m{i + 1:02d}.mp4", "note": note, "sticker": sticker,
                   "poster": "data:image/jpeg;base64," + base64.b64encode(open(poster, "rb").read()).decode()}
        os.remove(poster)
        print(i + 1, name, f"{os.path.getsize(mp4) // 1024} KB")
    open(os.path.join(OUT, "videos.js"), "w", encoding="utf-8").write("window.CLOUD_VIDEOS=" + json.dumps(meta, ensure_ascii=False) + ";\n")


if __name__ == "__main__":
    main()
