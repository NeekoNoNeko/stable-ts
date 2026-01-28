# -*- coding: utf-8 -*-
"""
PDF处理器模块

功能：从PDF文件中提取文本，支持清洗页码、水印和分隔符

依赖：pymupdf (fitz)

示例：
    from ebook_tools import PDFProcessor

    processor = PDFProcessor(pdf_path="book.pdf")
    processor.extract("output.txt")
"""

import fitz
import regex as re
from pathlib import Path
from typing import Optional


class PDFProcessor:
    """
    PDF文本提取处理器

    从PDF文件中提取文本，自动清洗：
    - 页码（纯数字行）
    - 水印（可配置关键字）
    - 章节分隔符（***、---、——等）
    """

    def __init__(
        self,
        pdf_path: str,
        watermark: Optional[str] = "Goldenagato | mp4directs.com"
    ):
        """
        初始化PDF处理器

        Args:
            pdf_path: PDF文件路径
            watermark: 要剔除的水印关键字，设为None则不剔除水印
        """
        self.pdf_path = Path(pdf_path)
        self.watermark = watermark

    def _clean_line(self, line: str) -> Optional[str]:
        """
        清洗单行文本

        Returns:
            - None: 丢弃该行
            - "": 保留为空行
            - str: 保留内容
        """
        line = line.rstrip()

        # 空行：原样保留
        if not line.strip():
            return ""

        # 纯数字（页码）
        if re.fullmatch(r"\d+", line):
            return None

        # 水印
        if self.watermark and self.watermark in line:
            return None

        # 章节/时间跳转分隔符（*** / --- / —— 等）
        if re.fullmatch(r"[\*\-\u2014\u2013\s]{3,}", line):
            return ""

        return line

    def extract(self, output_path: str) -> Path:
        """
        从PDF提取文本并清洗

        Args:
            output_path: 输出文本文件路径

        Returns:
            输出文件Path对象
        """
        if not self.pdf_path.exists():
            raise FileNotFoundError(f"PDF文件不存在: {self.pdf_path}")

        doc = fitz.open(self.pdf_path)
        buf = []

        for page in doc:
            for block in page.get_text("dict")["blocks"]:
                if block.get("type") != 0:
                    continue

                for line in block["lines"]:
                    # 合并同一行的所有spans
                    raw = "".join(sp["text"] for sp in line["spans"])

                    cleaned = self._clean_line(raw)
                    if cleaned is not None:
                        buf.append(cleaned)
                        buf.append("\n")

            buf.append("\n")  # 页与页之间强制空行

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        output_file.write_text("".join(buf), encoding="utf-8")

        print(f"✅ PDF转文本完成：{output_file}")
        return output_file

    def extract_all_pages(self) -> str:
        """
        提取所有页面文本（不清洗）

        Returns:
            原始文本内容
        """
        if not self.pdf_path.exists():
            raise FileNotFoundError(f"PDF文件不存在: {self.pdf_path}")

        doc = fitz.open(self.pdf_path)
        text = ""

        for page in doc:
            text += page.get_text()

        return text
