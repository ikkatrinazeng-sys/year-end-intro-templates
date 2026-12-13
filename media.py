"""共用的素材工具：把视频抽成 30fps 的图片序列，按需取某一帧。
素材写法：路径，或 "路径@秒数"（从第几秒开始取）。照片也可以用，会当成静止画面。"""
import json, os, re, subprocess, sys
from PIL import Image, ImageOps

FPS = 30
VIDEO_EXT = (".mp4", ".mov", ".m4v", ".avi", ".mkv", ".webm", ".3gp")
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp", ".heic")
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, ".frames")


def split_src(spec):
    if "@" in spec and not os.path.exists(spec):
        src, off = spec.rsplit("@", 1)
        return src, float(off)
    return spec, 0.0


def probe(src):
    """(时长秒, 是否 iPhone HDR, 旋转角度)"""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_transfer:stream_side_data=rotation:format=duration",
                        "-of", "default=nw=1", src], capture_output=True, text=True).stdout
    dur = re.search(r"duration=([\d.]+)", r)
    rot = re.search(r"rotation=(-?\d+)", r)
    return (float(dur.group(1)) if dur else 0.0), ("arib-std-b67" in r or "smpte2084" in r), (int(rot.group(1)) if rot else 0)


def natural_key(name):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", name)]


def list_pool(folder):
    """素材文件夹里的视频和照片，按文件名自然排序（1, 2, ..., 10）。"""
    files = [f for f in os.listdir(folder) if f.lower().endswith(VIDEO_EXT + IMAGE_EXT) and not f.startswith(".")]
    return [os.path.join(folder, f) for f in sorted(files, key=natural_key)]


def crop_anchor(src):
    """取景.txt（放在 素材 文件夹里）：每行「文件名 0~1」，裁剪时画面保留靠上(0)、居中(0.5)还是靠下(1)的部分。"""
    name = os.path.basename(src)
    for d in (os.path.dirname(src), os.path.dirname(os.path.dirname(src))):
        f = os.path.join(d, "取景.txt")
        if os.path.exists(f):
            for line in open(f, encoding="utf-8"):
                bits = line.split()
                if len(bits) >= 2 and not line.startswith("#") and bits[0] == name:
                    return min(1.0, max(0.0, float(bits[1])))
    return 0.5


class Clip:
    """一个素材位：w×h 大小，从 start 秒（片头时间）开始播放，need 秒够用。"""

    def __init__(self, spec, w, h, need, tag):
        src, off = split_src(spec)
        if not os.path.exists(src):
            sys.exit(f"找不到素材：{src}")
        self.w, self.h = w, h
        self.still = None
        if src.lower().endswith(VIDEO_EXT):
            self.dir = os.path.join(CACHE, f"{tag}_{w}x{h}")
            dur, hdr, rot = probe(src)
            if off == 0.0:   # 没指定起点：长视频从中间偏前取，避开刚按下录制的晃动（最多跳过 3 秒）
                off = round(min(3.0, max(0.0, (dur - need) / 2)), 2)
            # iPhone HDR：交给系统（VideoToolbox）转成普通色彩，颜色和相册里看到的一致，不加任何滤镜
            pre = ["-hwaccel", "videotoolbox", "-hwaccel_output_format", "videotoolbox_vld", "-noautorotate"] if hdr else []
            turn = {-90: "transpose=1,", 270: "transpose=1,", 90: "transpose=2,", -270: "transpose=2,", 180: "hflip,vflip,", -180: "hflip,vflip,"}.get(rot, "")
            look = "scale_vt=color_matrix=bt709:color_primaries=bt709:color_transfer=bt709,hwdownload,format=p010le,format=yuv420p," + turn if hdr else ""
            a = crop_anchor(src)
            key = f"{os.path.abspath(src)}|{os.path.getmtime(src)}|{off}|{need:.2f}|{look}" + (f"|{a}" if a != 0.5 else "")
            stamp = os.path.join(self.dir, ".src")
            if not (os.path.exists(stamp) and open(stamp).read() == key):
                subprocess.run(["rm", "-rf", self.dir])
                os.makedirs(self.dir)
                r = subprocess.run(["ffmpeg", "-v", "error", *pre, "-ss", str(off), "-i", src, "-t", f"{need:.2f}", "-an",
                                    "-vf", f"{look}fps={FPS},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}:(iw-{w})/2:(ih-{h})*{a}",
                                    "-q:v", "2", os.path.join(self.dir, "%04d.jpg")])
                if r.returncode != 0:
                    sys.exit(f"读不了视频：{src}")
                open(stamp, "w").write(key)
            self.n = len([f for f in os.listdir(self.dir) if f.endswith(".jpg")])
            if self.n == 0:
                sys.exit(f"视频里没取到画面：{src}（起点 {off} 秒是不是超过视频长度了？）")
        else:
            self.n = 1
            self.still = ImageOps.fit(ImageOps.exif_transpose(Image.open(src)).convert("RGB"), (w, h), Image.LANCZOS)
        self._k, self._im = None, None
        # 记下这个位置用了哪段素材、从第几秒取、要播多久，make_all 用它把视频原声对上画面
        log = os.environ.get("CLIP_LOG")
        if log:
            with open(log, "a", encoding="utf-8") as f:
                f.write(json.dumps({"tag": tag, "src": os.path.abspath(src), "off": off if self.still is None else 0,
                                    "need": need, "video": self.still is None}, ensure_ascii=False) + "\n")

    def path(self, k):
        """第 k 帧的文件路径（给网页渲染用）；照片返回 None。"""
        if self.still is not None:
            return None
        return os.path.join(self.dir, f"{min(max(k, 0), self.n - 1) + 1:04d}.jpg")

    def at(self, k):
        if self.still is not None:
            return self.still
        k = min(max(k, 0), self.n - 1)
        if k != self._k:
            self._k, self._im = k, Image.open(self.path(k)).convert("RGB")
        return self._im
