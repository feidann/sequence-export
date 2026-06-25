#!/usr/bin/env python3
"""
将序列帧原尺寸居中放入固定画布（不缩放）。
超出画布的部分居中裁剪，不足的部分透明填充。

    frames/
        序列A/          →  frames/序列A_500/
            0001.png ...
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FRAMES_DIR = ROOT / "frames"

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".tga", ".bmp", ".tif", ".tiff"}


def check_ffmpeg() -> str:
    path = shutil.which("ffmpeg")
    if not path:
        sys.exit("错误：未找到 ffmpeg，请先安装：https://ffmpeg.org/download.html")
    return path


def list_frames(directory: Path) -> list[Path]:
    return sorted(
        p for p in directory.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    )


def build_center_filter(width: int, height: int) -> str:
    """居中裁剪 + 透明画布填充，保持原始像素不缩放。"""
    return (
        f"crop='min(iw\\,{width})':'min(ih\\,{height})':"
        f"'(iw-min(iw\\,{width}))/2':'(ih-min(ih\\,{height}))/2',"
        f"pad={width}:{height}:'(ow-{width})/2':'(oh-{height})/2':color=0x00000000,"
        "format=rgba"
    )


def center_sequence(
    *,
    src_dir: Path,
    dst_dir: Path,
    width: int,
    height: int,
) -> int:
    ffmpeg = check_ffmpeg()
    frames = list_frames(src_dir)
    if not frames:
        sys.exit(f"错误：{src_dir} 中没有找到支持的图片序列帧")

    dst_dir.mkdir(parents=True, exist_ok=True)
    vf = build_center_filter(width, height)

    print("=" * 60)
    print("序列名称 :", src_dir.name)
    print("输入目录 :", src_dir)
    print("输出目录 :", dst_dir)
    print("画布尺寸 :", f"{width}x{height}")
    print("处理帧数 :", len(frames))
    print()

    for i, frame in enumerate(frames, 1):
        out_path = dst_dir / frame.name
        cmd = [
            ffmpeg,
            "-y",
            "-i",
            str(frame),
            "-vf",
            vf,
            str(out_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            sys.exit(f"处理失败 {frame.name}:\n{result.stderr}")

        if i % 50 == 0 or i == len(frames):
            print(f"  进度 {i}/{len(frames)}")

    print(f"\n完成：{dst_dir}（{len(frames)} 帧）\n")
    return len(frames)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="将序列帧原尺寸居中放入固定画布（不缩放，超出裁剪、不足透明填充）"
    )
    parser.add_argument(
        "-s",
        "--sequence",
        required=True,
        help="要处理的序列文件夹名称（位于 frames/ 下）",
    )
    parser.add_argument(
        "-W",
        "--width",
        type=int,
        default=500,
        help="画布宽度（默认 500）",
    )
    parser.add_argument(
        "-H",
        "--height",
        type=int,
        default=None,
        help="画布高度（默认与宽度相同，即正方形）",
    )
    parser.add_argument(
        "-o",
        "--output",
        default=None,
        help="输出文件夹名称（默认：{序列名}_{宽}，保存到 frames/）",
    )
    args = parser.parse_args()

    height = args.height if args.height is not None else args.width
    if args.width <= 0 or height <= 0:
        sys.exit("错误：画布宽高必须 > 0")

    src_dir = FRAMES_DIR / args.sequence
    if not src_dir.is_dir():
        sys.exit(f"错误：序列目录不存在：{src_dir}")

    out_name = args.output or f"{args.sequence}_{args.width}"
    dst_dir = FRAMES_DIR / out_name

    center_sequence(
        src_dir=src_dir,
        dst_dir=dst_dir,
        width=args.width,
        height=height,
    )


if __name__ == "__main__":
    main()
