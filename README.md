# sequence-export

将序列帧导出为 **WebM**、**APNG** 或 **GIF** 的轻量脚本，支持透明背景，并保持原始分辨率与宽高比。

| 脚本 | 输出格式 | 说明 |
|------|----------|------|
| `export_webm.py` | WebM (VP9) | 视觉近无损，体积较小，适合网页动效 |
| `export_apng.py` | APNG | PNG 无损动画，兼容性好，适合贴纸、图标 |
| `export_gif.py` | GIF | 通用兼容，支持调色板优化与体积压缩 |
| `center_frames.py` | — | 预处理：将序列帧居中放入固定画布 |

## 目录结构

```
sequence-export/
├── frames/              # 每个序列单独一个子文件夹（内容不纳入版本库）
│   ├── 动画A/
│   │   ├── 0001.png
│   │   └── ...
│   ├── 动画A_500/     # center_frames.py 输出（居中 500×500 画布）
│   └── 动画B/
│       ├── frame_0001.png
│       └── ...
├── webm/                # WebM 输出目录
├── apng/                # APNG 输出目录
├── gif/                 # GIF 输出目录
├── export_webm.py
├── export_apng.py
├── export_gif.py
├── center_frames.py
└── README.md
```

每个序列放在 `frames/` 下的**独立文件夹**里，不要把图片直接丢在 `frames/` 根目录。  
支持命名如：`frame_0001.png`、`shot_01_0001.png`、`0001.png`（png / jpg / webp 等均可）。

## 依赖

- [FFmpeg](https://ffmpeg.org/)（WebM 需包含 `libvpx-vp9`）
- [gifsicle](https://www.lcdf.org/gifsicle/)（可选，GIF 导出时进一步减小体积）

```bash
# macOS
brew install ffmpeg
brew install gifsicle   # 可选
```

## 使用方法

1. 在 `frames/` 下新建文件夹（名称即序列名），把该序列的所有帧放进去  
2. 在项目根目录打开终端，运行下方命令  
3. 导出的文件会出现在 `webm/`、`apng/` 或 `gif/` 目录

### WebM 常用命令

```bash
# 转化 frames/ 下所有文件夹（每个文件夹输出一个同名 .webm）
python3 export_webm.py

# 只转化某一个文件夹（把「动画A」换成你的文件夹名）
python3 export_webm.py -s 动画A

# 指定播放倍速（2.0 = 两倍速，0.5 = 半速）
python3 export_webm.py -s 动画A --speed 2.0
```

### APNG 常用命令

```bash
# 转化 frames/ 下所有文件夹（每个文件夹输出一个同名 .png 动图）
python3 export_apng.py

# 只转化某一个文件夹
python3 export_apng.py -s 动画A

# 指定帧率与无限循环（默认即为无限循环）
python3 export_apng.py -s 动画A -f 30

# 只播放一次（不循环）
python3 export_apng.py -s 动画A --plays 1
```

### GIF 常用命令

```bash
# 转化 frames/ 下所有文件夹（每个文件夹输出一个同名 .gif）
python3 export_gif.py

# 只转化某一个文件夹
python3 export_gif.py -s 动画A

# 体积优先（有损压缩，适合线条/简单图形）
python3 export_gif.py -s 动画A -p high

# 控制体积：抽帧 + 限制输出尺寸
python3 export_gif.py -s 动画A --skip 2 -W 400
```

### 序列帧居中画布（预处理）

将序列帧**保持原始像素不缩放**，居中放入固定尺寸画布：超出部分居中裁剪，不足部分透明填充。输出仍保存在 `frames/` 下，便于后续再导出。

```bash
# 将 frames/动画A 居中放入 500×500 画布，输出到 frames/动画A_500/
python3 center_frames.py -s 动画A

# 指定画布宽度（默认 500，高度默认与宽度相同）
python3 center_frames.py -s 动画A -W 800

# 指定宽高（非正方形画布）
python3 center_frames.py -s 动画A -W 800 -H 600

# 自定义输出文件夹名称（默认 {序列名}_{宽}）
python3 center_frames.py -s 动画A -W 500 -o 动画A_居中

# 处理完成后，可对输出目录继续导出
python3 export_webm.py -s 动画A_500
python3 export_apng.py -s 动画A_500
python3 export_gif.py -s 动画A_500
```

### 其他选项（WebM / APNG / GIF 通用）

```bash
# 指定帧率（默认 24fps）
python3 export_webm.py -s 动画A -f 30
python3 export_apng.py -s 动画A -f 30
python3 export_gif.py -s 动画A -f 30

# 自定义输出文件名（仅单个文件夹时有效）
python3 export_webm.py -s 动画A -o my_animation.webm
python3 export_apng.py -s 动画A -o my_animation.png
python3 export_gif.py -s 动画A -o my_animation.gif

# 压缩预设
python3 export_webm.py -s 动画A -p lossless
python3 export_gif.py -s 动画A -p high
```

## 格式选择建议

| 场景 | 推荐格式 |
|------|----------|
| 网页动效、需透明、体积敏感 | WebM |
| 需要 PNG 无损、贴纸/图标 | APNG |
| 需最大兼容性（IM、文档、旧系统） | GIF |
| 长序列、高分辨率 | 优先 WebM，GIF 建议配合 `--skip` 或 `-p high` |

## 编码预设

### WebM（VP9）

| 预设 | 说明 |
|------|------|
| `near-lossless` | 视觉无损，体积适中（**默认**） |
| `lossless` | 完全无损，体积最大 |
| `high` | 高质量有损，体积最小 |

### APNG（PNG 无损）

| 预设 | 说明 |
|------|------|
| `near-lossless` | 平衡压缩与速度（**默认**） |
| `lossless` | 最快编码，体积较大 |
| `high` | 最佳压缩，体积最小（仍为无损） |

### GIF

| 预设 | 说明 |
|------|------|
| `near-lossless` | 64 色调色板，画质较好（**默认**） |
| `lossless` | 256 色，体积较大 |
| `high` | 32 色 + 有损压缩，体积最小 |

## 参数

### WebM / APNG / GIF

```
-f, --fps           输出帧率（默认 24）
-s, --sequence      仅导出指定名称的序列文件夹
--speed             播放倍速（默认 1.0；2.0 为两倍速）
-p, --preset        编码/压缩预设：lossless / near-lossless / high
-o, --output        输出文件名（仅单个序列时有效）
--pattern           手动指定帧模式，如 frame_%04d.png
--start-number      起始帧编号（默认自动检测）
--skip              抽帧间隔，每 N 帧取 1 帧（默认 1）
--plays             循环次数，0 为无限循环（仅 APNG，默认 0）
```

WebM 额外支持 `--crf`；GIF 在已安装 gifsicle 时会自动二次优化。

### center_frames.py

```
-s, --sequence      要处理的序列文件夹名称（位于 frames/ 下，必填）
-W, --width         画布宽度（默认 500）
-H, --height        画布高度（默认与宽度相同，即正方形）
-o, --output        输出文件夹名称（默认 {序列名}_{宽}，保存到 frames/）
```
