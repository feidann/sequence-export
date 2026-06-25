#!/usr/bin/env python3
"""
将 frames/ 下各子文件夹中的序列帧分别导出为 WebM（VP9，近无损压缩，支持透明通道）。

目录结构：
    frames/
        序列A/
            0001.png ...
        序列B/
            frame_0001.png ...
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FRAMES_DIR = ROOT / "frames"
WEBM_DIR = ROOT / "webm"

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".tga", ".bmp", ".tif", ".tiff"}
ALPHA_PIX_FMTS = {"rgba", "bgra", "argb", "abgr", "ya8", "yuva420p", "yuva444p"}


def check_ffmpeg() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        sys.exit("错误：未找到 ffmpeg，请先安装：https://ffmpeg.org/download.html")
    return path


def list_frames(directory: Path) -> list[Path]:
    return sorted(
        p for p in directory.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    )


def list_sequence_dirs(base: Path) -> list[Path]:
    """列出 frames/ 下所有包含序列帧的子文件夹。"""
    if not base.is_dir():
        sys.exit(f"错误：序列帧目录不存在：{base}")

    sequences: list[Path] = []
    for subdir in sorted(base.iterdir()):
        if not subdir.is_dir() or subdir.name.startswith("."):
            continue
        if list_frames(subdir):
            sequences.append(subdir)

    if not sequences:
        sys.exit(
            f"错误：{base} 下没有找到包含序列帧的子文件夹\n"
            "请将每个序列帧放入 frames/ 下的独立文件夹中"
        )
    return sequences


def probe_frame(path: Path) -> tuple[int, int, bool]:
    """读取首帧宽高，并判断是否含透明通道。"""
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        sys.exit("错误：未找到 ffprobe")

    result = subprocess.run(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=width,height,pix_fmt",
            "-of",
            "json",
            str(path),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    data = json.loads(result.stdout)
    stream = data["streams"][0]
    width = int(stream["width"])
    height = int(stream["height"])
    pix_fmt = stream.get("pix_fmt", "")
    has_alpha = pix_fmt in ALPHA_PIX_FMTS or "a" in pix_fmt
    return width, height, has_alpha


def detect_pattern(frames: list[Path]) -> tuple[str, int]:
    """根据首帧文件名推断 ffmpeg 输入模式与起始编号。"""
    name = frames[0].stem
    match = re.search(r"(\d+)$", name)
    if not match:
        return f"{frames[0].name}", 1

    num = match.group(1)
    prefix = name[: match.start()]
    suffix = frames[0].suffix
    ext = suffix.lstrip(".")

    width = len(num)
    expected = int(num)
    for i, frame in enumerate(frames):
        m = re.search(r"(\d+)$", frame.stem)
        if not m or len(m.group(1)) != width or int(m.group(1)) != expected + i:
            return f"{frames[0].name}", 1

    pattern = f"{prefix}%0{width}d.{ext}"
    return pattern, expected


def even_dim(value: int) -> int:
    """yuva420p 要求宽高为偶数。"""
    return value if value % 2 == 0 else value - 1


def resolve_output_size(
    src_w: int,
    src_h: int,
    width: int | None,
    height: int | None,
) -> tuple[int, int]:
    if width is None and height is None:
        return even_dim(src_w), even_dim(src_h)

    if width is not None and height is not None:
        return even_dim(width), even_dim(height)

    if width is not None:
        out_h = round(src_h * width / src_w)
        return even_dim(width), even_dim(out_h)

    assert height is not None
    out_w = round(src_w * height / src_h)
    return even_dim(out_w), even_dim(height)


def build_vp9_args(preset: str, *, has_alpha: bool, crf: int | None = None) -> list[str]:
    """VP9 编码参数：透明序列使用 yuva 像素格式保留 Alpha。"""
    common = [
        "-c:v",
        "libvpx-vp9",
        "-row-mt",
        "1",
        "-tile-columns",
        "2",
        "-frame-parallel",
        "1",
    ]
    if has_alpha:
        # alpha_mode=1 让 Chrome 等浏览器正确解码透明通道
        common.extend(["-auto-alt-ref", "0", "-metadata:s:v:0", "alpha_mode=1"])

    pix_fmts = (
        {"lossless": "yuva444p", "near-lossless": "yuva420p", "high": "yuva420p"}
        if has_alpha
        else {"lossless": "yuv444p", "near-lossless": "yuv444p", "high": "yuv420p"}
    )
    crf_values = {"lossless": 0, "near-lossless": 4, "high": 10}

    if preset not in pix_fmts:
        sys.exit(f"错误：未知预设 {preset!r}，可选：{', '.join(pix_fmts)}")

    if preset == "lossless" and crf is None:
        return common + [
            "-lossless",
            "1",
            "-crf",
            "0",
            "-b:v",
            "0",
            "-pix_fmt",
            pix_fmts[preset],
        ]

    actual_crf = crf if crf is not None else crf_values[preset]
    return common + [
        "-crf",
        str(actual_crf),
        "-b:v",
        "0",
        "-pix_fmt",
        pix_fmts[preset],
    ]


def export_sequence(
    *,
    frames_dir: Path,
    output_name: str,
    fps: float,
    preset: str,
    start_number: int | None,
    pattern: str | None,
    width: int | None,
    height: int | None,
    skip: int,
    crf: int | None,
    speed: float,
) -> Path:
    ffmpeg = check_ffmpeg()
    frames = list_frames(frames_dir)
    if not frames:
        sys.exit(f"错误：{frames_dir} 中没有找到支持的图片序列帧")

    auto_pattern, auto_start = detect_pattern(frames)
    input_pattern = pattern or auto_pattern
    start_num = start_number if start_number is not None else auto_start

    src_w, src_h, has_alpha = probe_frame(frames[0])
    out_w, out_h = resolve_output_size(src_w, src_h, width, height)

    WEBM_DIR.mkdir(parents=True, exist_ok=True)
    if not output_name.endswith(".webm"):
        output_name += ".webm"
    output_path = WEBM_DIR / output_name

    vf_parts: list[str] = []
    if skip > 1:
        vf_parts.append(f"select='not(mod(n\\,{skip}))'")
        output_frames = (len(frames) + skip - 1) // skip
    else:
        output_frames = len(frames)

    base_fps = fps / skip if skip > 1 else fps
    output_fps = base_fps * speed
    if skip > 1 or speed != 1.0:
        vf_parts.append(f"setpts=N/{output_fps}/TB")

    if out_w != src_w or out_h != src_h:
        vf_parts.append(f"scale={out_w}:{out_h}:flags=lanczos")
    if has_alpha:
        vf_parts.append("format=rgba")

    cmd = [
        ffmpeg,
        "-y",
        "-framerate",
        str(fps),
        "-start_number",
        str(start_num),
        "-i",
        str(frames_dir / input_pattern),
    ]
    if vf_parts:
        cmd.extend(["-vf", ",".join(vf_parts)])
    cmd.extend(build_vp9_args(preset, has_alpha=has_alpha, crf=crf))
    if skip > 1 or speed != 1.0:
        cmd.extend(["-r", str(output_fps)])
    cmd.extend(["-an", str(output_path)])

    print("=" * 60)
    print("序列名称 :", frames_dir.name)
    print("输入目录 :", frames_dir)
    print("源帧数量 :", len(frames))
    if skip > 1:
        print("抽帧间隔 :", f"每 {skip} 帧取 1 帧")
    if speed != 1.0:
        print("播放倍速 :", f"{speed}x")
    print("输出帧数 :", output_frames)
    print("输入模式 :", input_pattern, f"(start_number={start_num})")
    print("源尺寸   :", f"{src_w}x{src_h}")
    print("输出尺寸 :", f"{out_w}x{out_h}")
    print("透明通道 :", "是" if has_alpha else "否")
    print("编码预设 :", preset, f"(CRF {crf})" if crf is not None else "")
    print("输出帧率 :", output_fps)
    print("预计时长 :", f"{output_frames / output_fps:.2f}s")
    print("输出文件 :", output_path)
    print("执行命令 :", " ".join(cmd))
    print()

    result = subprocess.run(cmd, capture_output=False)
    if result.returncode != 0:
        sys.exit(result.returncode)

    size_kb = output_path.stat().st_size / 1024
    if size_kb < 1024:
        print(f"完成：{output_path} ({size_kb:.0f} KB)\n")
    else:
        print(f"完成：{output_path} ({size_kb / 1024:.2f} MB)\n")
    return output_path


def export_all(
    *,
    fps: float,
    preset: str,
    output_name: str | None,
    start_number: int | None,
    pattern: str | None,
    width: int | None,
    height: int | None,
    sequence: str | None,
    skip: int,
    crf: int | None,
    speed: float,
) -> list[Path]:
    sequences = list_sequence_dirs(FRAMES_DIR)

    if sequence:
        matches = [d for d in sequences if d.name == sequence]
        if not matches:
            available = ", ".join(d.name for d in sequences)
            sys.exit(f"错误：未找到序列文件夹 {sequence!r}，可选：{available}")
        sequences = matches

    if output_name and len(sequences) > 1:
        sys.exit("错误：批量导出多个序列时不能使用 -o/--output，输出文件将按文件夹名自动命名")

    outputs: list[Path] = []
    for seq_dir in sequences:
        name = output_name or f"{seq_dir.name}.webm"
        outputs.append(
            export_sequence(
                frames_dir=seq_dir,
                output_name=name,
                fps=fps,
                preset=preset,
                start_number=start_number,
                pattern=pattern,
                width=width,
                height=height,
                skip=skip,
                crf=crf,
                speed=speed,
            )
        )

    if len(outputs) > 1:
        total_mb = sum(p.stat().st_size for p in outputs) / (1024 * 1024)
        print(f"全部完成：共导出 {len(outputs)} 个 WebM，合计 {total_mb:.2f} MB")

    return outputs


def main() -> None:
    parser = argparse.ArgumentParser(
        description="将 frames/ 下各子文件夹中的序列帧分别导出为 WebM（支持透明背景）"
    )
    parser.add_argument(
        "-f",
        "--fps",
        type=float,
        default=24.0,
        help="输出帧率（默认 24）",
    )
    parser.add_argument(
        "-p",
        "--preset",
        choices=["lossless", "near-lossless", "high"],
        default="near-lossless",
        help="编码质量预设（默认 near-lossless，视觉无损且体积较小）",
    )
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help="输出文件名（仅导出单个序列时有效，保存到 webm/）",
    )
    parser.add_argument(
        "-s",
        "--sequence",
        default=None,
        help="仅导出指定名称的序列文件夹（默认导出 frames/ 下全部序列）",
    )
    parser.add_argument(
        "--pattern",
        default=None,
        help="手动指定帧文件名模式，如 frame_%%04d.png",
    )
    parser.add_argument(
        "--start-number",
        type=int,
        default=None,
        help="起始帧编号（默认自动检测）",
    )
    parser.add_argument(
        "-W",
        "--width",
        type=int,
        default=None,
        help="输出宽度（默认保持源宽度；与 --height 配合可指定输出尺寸）",
    )
    parser.add_argument(
        "-H",
        "--height",
        type=int,
        default=None,
        help="输出高度（默认保持源高度；仅指定一边时按原比例缩放）",
    )
    parser.add_argument(
        "--skip",
        type=int,
        default=1,
        help="抽帧间隔，每 N 帧取 1 帧（默认 1 不抽帧）",
    )
    parser.add_argument(
        "--crf",
        type=int,
        default=None,
        help="自定义 CRF 值（覆盖预设，数值越大体积越小）",
    )
    parser.add_argument(
        "--speed",
        type=float,
        default=1.0,
        help="播放倍速（默认 1.0；2.0 为两倍速）",
    )
    args = parser.parse_args()

    if args.skip < 1:
        sys.exit("错误：--skip 必须 >= 1")
    if args.speed <= 0:
        sys.exit("错误：--speed 必须 > 0")

    export_all(
        fps=args.fps,
        preset=args.preset,
        output_name=args.output,
        start_number=args.start_number,
        pattern=args.pattern,
        width=args.width,
        height=args.height,
        sequence=args.sequence,
        skip=args.skip,
        crf=args.crf,
        speed=args.speed,
    )


if __name__ == "__main__":
    main()
