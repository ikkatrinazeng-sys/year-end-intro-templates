"""一键出片：读「素材」文件夹里的视频/照片，渲染 4 个片头，再按 01→04（→05 正片）串成一条。

用法：
  .venv/bin/python make_all.py            # 全部重做
  .venv/bin/python make_all.py 2 4        # 只重做第 2、4 个，其余用「输出」里已有的，再重新串

素材放法（二选一）：
  A. 分子文件夹（推荐，想让哪段放哪个片头更可控）：
       素材/01_转盘/      12 段（1–12 月）
       素材/02_文件夹弹出/ 24 段（6 个文件夹 × 4 张）
       素材/03_打字机/     9 段（春 夏 秋 冬，右侧 2 张，中间 3 张拍立得）
       素材/04_档案夹/     6 段
       素材/05_正片/       可选：放进来的视频按顺序接在 4 个片头后面
  B. 全扔进「素材」根目录：按拍摄时间先后依次分给 01→04，共 51 段。
不够数量时会循环重复使用已有的素材，所以给多少都能出片。
想让某段视频从中间开始：在它所在的文件夹放一个 起点.txt，每行「文件名 秒数」，例如：IMG_1234.MOV 2.5
"""
import json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from media import list_pool, split_src

PY = os.path.join(HERE, ".venv", "bin", "python")
if not os.path.exists(PY):
    PY = sys.executable
POOL = os.path.join(HERE, "素材")
OUT = os.path.join(HERE, "输出")
TYPEWRITER = os.path.join(HERE, "03_打字机")
FOLDER_TAB = os.path.join(HERE, "04_档案夹")

PARTS = [  # 编号, 子文件夹, 需要几段, 输出文件
    (1, "01_转盘", 12, "01_转盘.mp4"),
    (2, "02_文件夹弹出", 24, "02_文件夹弹出.mp4"),
    (3, "03_打字机", 9, "03_打字机.mp4"),
    (4, "04_档案夹", 6, "04_档案夹.mp4"),
]


def with_offsets(folder, files):
    """读 起点.txt，把需要从中间开始的视频写成 path@秒。"""
    f = os.path.join(folder, "起点.txt")
    offs = {}
    if os.path.exists(f):
        for line in open(f, encoding="utf-8"):
            bits = line.strip().rsplit(None, 1)
            if len(bits) == 2:
                offs[bits[0]] = bits[1]
    return [p + "@" + offs[os.path.basename(p)] if os.path.basename(p) in offs else p for p in files]


def shot_time(path):
    """拍摄时间，用来按时间先后排：dji 文件名里带日期，其余读视频里的拍摄时间。"""
    name = os.path.basename(split_src(path)[0])
    m = re.match(r"dji_mimo_(\d{8})_(\d{6})", name)
    if m:
        d, t = m.groups()
        return f"{d[:4]}-{d[4:6]}-{d[6:]}T{t[:2]}:{t[2:4]}:{t[4:]}"
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format_tags=creation_time", "-of", "csv=p=0", split_src(path)[0]],
                       capture_output=True, text=True).stdout.strip()
    return r[:19] or "9999"


def take(files, n):
    if not files:
        sys.exit("「素材」文件夹里还没有视频或照片。")
    return [files[k % len(files)] for k in range(n)]


def assign():
    subs = {sub for _, sub, _, _ in PARTS} | {"05_正片"}
    has_sub = any(os.path.isdir(os.path.join(POOL, s)) for s in subs)
    plan = {}
    if has_sub:
        root_files = with_offsets(POOL, list_pool(POOL))
        for num, sub, n, _ in PARTS:
            d = os.path.join(POOL, sub)
            files = with_offsets(d, list_pool(d)) if os.path.isdir(d) else []
            plan[num] = take(files or root_files, n)
    else:
        files = sorted(with_offsets(POOL, list_pool(POOL)), key=shot_time)   # 按拍摄时间先后
        k = 0
        for num, _, n, _ in PARTS:
            chunk = files[k:k + n]
            k += n
            plan[num] = take(chunk or files, n)
    # 指定.txt：每行「片头号 位置号 文件名」，把某个位置换成指定的视频（文件可以在 素材 或 素材/备用 里）
    spec = os.path.join(POOL, "指定.txt")
    if os.path.exists(spec):
        for line in open(spec, encoding="utf-8"):
            bits = line.strip().split(None, 2)
            if len(bits) == 3 and bits[0].isdigit() and bits[1].isdigit():
                for d in (POOL, os.path.join(POOL, "备用")):
                    f = os.path.join(d, bits[2].split("@")[0])
                    if os.path.exists(f):
                        plan[int(bits[0])][int(bits[1]) - 1] = os.path.join(d, bits[2])
                        break
                else:
                    sys.exit(f"指定.txt 里的文件找不到：{bits[2]}")
    d5 = os.path.join(POOL, "05_正片")
    main = list_pool(d5) if os.path.isdir(d5) else []
    return plan, main


def run(cmd, cwd=None):
    print("  $", " ".join(os.path.basename(c) if os.path.sep in c and len(c) > 60 else c for c in cmd[:4]), "...", flush=True)
    r = subprocess.run(cmd, cwd=cwd)
    if r.returncode != 0:
        sys.exit(f"出错了，停在这一步：{' '.join(cmd[:3])}")


def render(num, media, out):
    log = os.path.join(HERE, ".frames", f"clips_{num}.jsonl")
    os.makedirs(os.path.dirname(log), exist_ok=True)
    if os.path.exists(log):
        os.remove(log)
    os.environ["CLIP_LOG"] = log
    render_video(num, media, out)
    add_original_sound(num, out, log)


def render_video(num, media, out):
    if num == 1:
        run([PY, os.path.join(HERE, "01_转盘", "render.py"), out, "--media", *media])
        wav, tmp = out[:-4] + ".wav", out[:-4] + ".v.mp4"   # 转盘自己的音效（转入、落格、标题、贴纸、打字、五颗星）
        run([PY, os.path.join(HERE, "01_转盘", "sfx.py"), wav])
        os.replace(out, tmp)
        run(["ffmpeg", "-y", "-v", "error", "-i", tmp, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", out])
        os.remove(tmp); os.remove(wav)
    elif num == 2:
        run([PY, os.path.join(HERE, "02_文件夹弹出", "render.py"), out, "--media", *media])
    elif num == 3:
        run([PY, "scripts/render.py", "--media", *media], cwd=TYPEWRITER)
        run([PY, "scripts/sfx.py"], cwd=TYPEWRITER)
        run(["ffmpeg", "-y", "-v", "error", "-i", "out/video_tmp.mp4", "-i", "out/audio.wav", "-map", "0:v", "-map", "1:a",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", out], cwd=TYPEWRITER)
    elif num == 4:
        run([PY, "make_intro.py", out, *media], cwd=FOLDER_TAB)
        wav = out[:-4] + ".wav"
        if os.path.exists(wav):
            os.remove(wav)


# ---------- 视频原声 ----------
# 每个片头里「正在被看的那一段」放它自己的原声，片头音效压低。
# LEADS：按素材位置编号（从 0 起），轮到它出场时开始放它的原声，放到下一个出场为止。
LEADS = {1: list(range(12)),            # 转盘：每段在中间放大播放时
         2: [0, 4, 8, 12, 16, 20],      # 文件夹弹出：每个文件夹的第一张
         3: [0, 1, 2, 3],               # 打字机：春 夏 秋 冬
         4: [0, 2, 3, 5]}               # 档案夹：黄页、棕页、绿页、最后的满屏
TAIL = {1: 2.5, 2: 2.6, 3: 4.0, 4: 2.2}  # 最后一段原声最多再放几秒（慢慢淡出）
SFX_GAIN = 0.4                           # 片头自带音效的音量（原来是 1）


def add_original_sound(num, out, log):
    if not os.path.exists(log):
        return
    slots = [json.loads(l) for l in open(log, encoding="utf-8") if l.strip()]
    D = duration(out)
    leads = [(k, slots[k]) for k in LEADS[num] if k < len(slots)]
    starts = [D - s["need"] + 0.2 for _, s in leads]
    cmd, fl, names = ["ffmpeg", "-y", "-v", "error", "-i", out], [], []
    if has_audio(out):
        fl.append(f"[0:a]aresample=48000,aformat=channel_layouts=stereo,volume={SFX_GAIN}[sfx]")
        names.append("[sfx]")
    n = 0
    for j, (k, s) in enumerate(leads):
        ai = audio_stream(s["src"]) if s["video"] else None
        if ai is None:
            continue
        last = j == len(leads) - 1
        win = min(TAIL[num], D - starts[j]) if last else starts[j + 1] - starts[j]
        win = min(win, max(0.0, duration(s["src"]) - s["off"]))
        if win < 0.15:
            continue
        fo = min(1.2, win * 0.6) if last else min(0.12, win / 3)
        n += 1
        cmd += ["-ss", f"{s['off']:.3f}", "-t", f"{win:.3f}", "-i", s["src"]]
        fl.append(f"[{n}:{ai}]aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d=0.05,"
                  f"afade=t=out:st={win - fo:.3f}:d={fo:.3f},adelay={int(starts[j] * 1000)}:all=1[c{n}]")
        names.append(f"[c{n}]")
    if n == 0:
        return
    fl.append("".join(names) + f"amix=inputs={len(names)}:normalize=0:duration=longest,alimiter=limit=0.95,apad[a]")
    tmp = out[:-4] + ".snd.mp4"
    run(cmd + ["-filter_complex", ";".join(fl), "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
               "-t", f"{D:.3f}", "-movflags", "+faststart", tmp])
    os.replace(tmp, out)
    print(f"  加了 {n} 段视频原声", flush=True)


def audio_stream(f):
    """第一条能解码的音轨的编号；iPhone 的空间音频轨（apple_apac）ffmpeg 解不了，跳过。没有就返回 None。"""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index,codec_name", "-of", "csv=p=0", f],
                       capture_output=True, text=True).stdout
    for line in r.splitlines():
        bits = line.strip().split(",")
        if len(bits) >= 2 and bits[1] not in ("apple_apac", "unknown"):
            return int(bits[0])
    return None


def has_audio(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0", f],
                       capture_output=True, text=True)
    return bool(r.stdout.strip())


def concat(files, out):
    """统一成 1080×1920 / 30fps / 48k 立体声后首尾相接；没声音的段补静音。"""
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for f in files:
        cmd += ["-i", f]
    fl, n = [], len(files)
    for k, f in enumerate(files):
        fl.append(f"[{k}:v]scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2,"
                  f"fps=30,setsar=1,format=yuv420p[v{k}]")
        if has_audio(f):
            fl.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo[a{k}]")
        else:
            fl.append(f"aevalsrc=0:c=stereo:s=48000:d={duration(f)}[a{k}]")
    fl.append("".join(f"[v{k}][a{k}]" for k in range(n)) + f"concat=n={n}:v=1:a=1[v][a]")
    cmd += ["-filter_complex", ";".join(fl), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "21", "-preset", "medium",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out]
    run(cmd)


def duration(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f], capture_output=True, text=True)
    return float(r.stdout.strip())


if __name__ == "__main__":
    only = {int(a) for a in sys.argv[1:] if a.isdigit()}
    os.makedirs(OUT, exist_ok=True)
    plan, main = assign()
    outs = []
    for num, sub, n, name in PARTS:
        out = os.path.join(OUT, name)
        outs.append(out)
        if only and num not in only and os.path.exists(out):
            print(f"[{num}/4] {sub}：用已有的 {name}")
            continue
        print(f"[{num}/4] {sub}：{n} 个位置，用了 {len(set(plan[num]))} 段不同素材", flush=True)
        render(num, plan[num], out)
    final = os.path.join(OUT, "年终总结_片头合集.mp4")
    print("串起来" + (f"（加上 {len(main)} 段正片）" if main else "") + " ...", flush=True)
    concat(outs + main, final)
    print(f"完成：{final}（{duration(final):.1f} 秒）")
