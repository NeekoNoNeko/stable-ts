# -*- coding: utf-8 -*-
"""
电子书处理工具库

提供完整的电子书处理流水线，支持：
1. PDF转文本（提取并清洗）
2. 章节分割（根据目录识别）
3. 语义分割（SaT句级分割）
4. 语音对齐（生成SRT字幕）
5. EPUB制作（XHTML + SMIL）

安装依赖：
    pip install pymupdf regex wtpsplit-lite stable-whisper

使用示例：
    from ebook_tools import Pipeline, PDFProcessor, ChapterSplitter

    # 完整流水线
    pipeline = Pipeline(
        pdf_path="book.pdf",
        audio_path="book.mp3",
        output_dir="./output"
    )
    pipeline.run()

    # 单独使用某个模块
    processor = PDFProcessor(pdf_path="book.pdf")
    processor.extract("output.txt")
"""

__version__ = "1.0.0"
__author__ = "Matrix Agent"

from .pdf_processor import PDFProcessor
from .chapter_splitter import ChapterSplitter
from .text_processor import TextProcessor
from .speech_aligner import SpeechAligner
from .epub_converter import EPUBConverter
from .pipeline import Pipeline

__all__ = [
    "Pipeline",
    "PDFProcessor",
    "ChapterSplitter",
    "TextProcessor",
    "SpeechAligner",
    "EPUBConverter",
]
