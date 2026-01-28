# 电子书处理工具库 (ebook-tools)

一个功能完整的电子书处理库，支持从PDF提取文本、章节分割、语义分割、语音对齐到EPUB生成的完整流水线。

## 功能特性

1. **PDF处理** - 从PDF提取文本，自动清洗页码、水印、分隔符
2. **章节分割** - 根据目录识别章节并分割为独立文件
3. **语义分割** - 使用SaT模型进行句级语义分割
4. **语音对齐** - 使用Whisper模型进行语音-文本对齐，生成SRT字幕
5. **EPUB生成** - 将SRT转换为EPUB3 XHTML + SMIL格式

## 安装

```bash
# 克隆或下载库到本地
cd ebook_tools

# 安装依赖
pip install -r requirements.txt

# 或手动安装
pip install pymupdf regex wtpsplit-lite stable-whisper
```

## 快速开始

### 完整流水线

```python
from ebook_tools import Pipeline

# 初始化流水线
pipeline = Pipeline(
    pdf_path="book.pdf",      # PDF文件路径
    audio_path="book.mp3",    # 音频文件路径（用于语音对齐）
    output_dir="./output"     # 输出目录
)

# 运行完整流水线
results = pipeline.run()
```

### 单独使用各模块

```python
from ebook_tools import (
    PDFProcessor,
    ChapterSplitter,
    TextProcessor,
    SpeechAligner,
    EPUBConverter
)

# 1. PDF转文本
processor = PDFProcessor(pdf_path="book.pdf")
processor.extract("output.txt")

# 2. 章节分割
splitter = ChapterSplitter(
    input_file="output.txt",
    output_dir="./chapters"
)
chapters = splitter.split()

# 3. 语义分割
text_processor = TextProcessor(model_name="sat-3l-sm")
text_processor.process(
    input_txt="chapters/x01_Prologue.txt",
    output_txt="sentences/x01_Prologue.txt"
)

# 4. 语音对齐
aligner = SpeechAligner(model_size="base")
aligner.align(
    audio_file="audio.mp3",
    text_file="sentences/x01_Prologue.txt",
    output_file="subtitles/x01_Prologue.srt"
)

# 5. EPUB生成
converter = EPUBConverter(
    srt_file="subtitles/x01_Prologue.srt",
    audio_file="audio.mp3"
)
xhtml, smil = converter.convert()
```

## API文档

### PDFProcessor

```python
from ebook_tools import PDFProcessor

processor = PDFProcessor(
    pdf_path="book.pdf",
    watermark="Goldenagato | mp4directs.com"  # 水印关键字，设为None则不剔除
)

# 提取并清洗文本
processor.extract("output.txt")
```

### ChapterSplitter

```python
from ebook_tools import ChapterSplitter

splitter = ChapterSplitter(
    input_file="cleaned.txt",
    output_dir="./chapters",
    toc_keywords=["Table of Contents", "Contents"]  # 目录关键字
)

# 分割所有章节
chapters = splitter.split()

# 获取章节列表（不分割文件）
chapter_list = splitter.get_chapter_list()
```

### TextProcessor

```python
from ebook_tools import TextProcessor

processor = TextProcessor(model_name="sat-3l-sm")

# 处理文件
processor.process(
    input_txt="chapter.txt",
    output_txt="sentences.txt",
    stride=128,          # SaT模型步长
    block_size=256,      # SaT模型块大小
    min_chars=40,        # 语义拆行最小字符数
    max_chars=80         # 语义拆行最大字符数
)

# 直接处理文本
lines = processor.process_text("原始文本...")
```

### SpeechAligner

```python
from ebook_tools import SpeechAligner

aligner = SpeechAligner(model_size="base")  # tiny, base, small, medium, large

# 对齐音频和文本
aligner.align(
    audio_file="audio.mp3",
    text_file="sentences.txt",
    output_file="subtitles.srt",
    max_pause_duration=0.3,  # 分行停顿时长
    language="en"            # 音频语言
)
```

### EPUBConverter

```python
from ebook_tools import EPUBConverter

converter = EPUBConverter(
    srt_file="subtitles.srt",
    audio_file="audio.mp3"  # EPUB内部音频文件名
)

# 转换SRT到EPUB
converter.convert(
    output_dir="./epub",
    max_gap=1.0  # 段落合并最大时间间隔
)
```

### Pipeline

```python
from ebook_tools import Pipeline

pipeline = Pipeline(
    pdf_path="book.pdf",
    audio_path="book.mp3",
    output_dir="./output",
    # 自定义配置
    watermark="My Watermark",
    sat_model="sat-3l-sm",
    whisper_model="base",
    max_pause_duration=0.3,
    paragraph_gap=1.0
)

# 完整流水线
results = pipeline.run()

# 跳过某些阶段
results = pipeline.run(skip_steps=[2])  # 跳过章节分割

# 运行到特定阶段
results = pipeline.run(end_step=3)  # 只运行到语义分割

# 处理单个章节
results = pipeline.run_single_chapter(chapter_index=1)
```

## 输出目录结构

```
output/
├── cache/
│   ├── book_cleaned.txt    # 清洗后的PDF文本
│   ├── chapters/           # 分割后的章节
│   │   ├── x01_Prologue.txt
│   │   ├── x02_Chapter 1 Title.txt
│   │   └── ...
│   ├── sentence/          # 语义分割后的句子
│   │   ├── x01_Prologue.txt
│   │   └── ...
│   └── srt/               # SRT字幕文件
│       ├── x01_Prologue.srt
│       └── ...
└── epub/                  # EPUB文件
    ├── x01_Prologue.xhtml
    ├── x01_Prologue.smil
    └── ...
```

## 依赖说明

- **pymupdf (fitz)**: PDF文本提取
- **regex**: 增强正则表达式支持
- **wtpsplit-lite**: SaT句级分割模型
- **stable-whisper**: Whisper语音识别与对齐

## 许可证

MIT License

## 贡献

欢迎提交Issue和Pull Request！
