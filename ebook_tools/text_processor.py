# -*- coding: utf-8 -*-
"""
文本处理器模块

功能：文本清洗、语义分割、句级处理

依赖：wtpsplit-lite (SaT模型)

示例：
    from ebook_tools import TextProcessor

    processor = TextProcessor()
    processor.process(
        input_file="chapter.txt",
        output_file="sentences.txt",
        model_name="sat-3l-sm"
    )
"""

import re
from pathlib import Path
from typing import List, Optional, Callable


class TextProcessor:
    """
    文本语义处理器

    提供PDF/EPUB文本的清洗、规范化、语义分割功能。
    使用SaT模型进行句级分割，并支持长句的语义级拆行。
    """

    def __init__(self, model_name: str = "sat-3l-sm"):
        """
        初始化文本处理器

        Args:
            model_name: SaT模型名称，默认"sat-3l-sm"
        """
        self.model_name = model_name
        self._model = None

    def _get_model(self):
        """懒加载SaT模型"""
        if self._model is None:
            try:
                from wtpsplit_lite import SaT
                self._model = SaT(self.model_name)
            except ImportError:
                raise ImportError(
                    "需要安装 wtpsplit-lite: pip install wtpsplit-lite"
                )
        return self._model

    # =========================
    # PDF/OCR 文本清洗
    # =========================

    @staticmethod
    def clean_pdf_text(text: str) -> str:
        """
        清洗PDF/OCR文本的换行

        - 单换行/多换行 → 空格

        Args:
            text: 原始文本

        Returns:
            清洗后的文本
        """
        text = text.replace('\r\n', '\n').replace('\r', '\n')

        # 段内软换行
        text = re.sub(r'(?<!\n)\n(?!\n)', ' ', text)

        # 多换行
        text = re.sub(r'\n{2,}', ' ', text)

        return text.strip()

    # =========================
    # 破折号规范化
    # =========================

    @staticmethod
    def normalize_dashes(text: str) -> str:
        """
        规范化破折号（em/en dash）

        处理PDF/EPUB中常见的dash格式：
        myself—with → myself — with

        Args:
            text: 原始文本

        Returns:
            规范化后的文本
        """
        dash_chars = r'[\u2014\u2013\u2212]'  # em / en / minus

        # word—word → word — word
        text = re.sub(
            rf'(\w){dash_chars}(\w)',
            r'\1 — \2',
            text
        )

        # 统一空格
        text = re.sub(r'\s+—\s+', ' — ', text)

        return text

    # =========================
    # 章节标题处理
    # =========================

    @staticmethod
    def merge_split_chapter_titles(text: str) -> str:
        """
        合并被拆分的章节标题

        例如：
            Chapter 2:
            The Creeped-Out Maid
            →
            Chapter 2: The Creeped-Out Maid

        Args:
            text: 原始文本

        Returns:
            处理后的文本
        """
        lines = [l.strip() for l in text.splitlines()]
        merged = []
        i = 0

        while i < len(lines):
            line = lines[i]

            # Chapter N
            if re.match(r'^Chapter\s+\d+:\s*$', line, flags=re.IGNORECASE):
                if i + 1 < len(lines):
                    nxt = lines[i + 1]
                    if nxt and nxt[0].isupper():
                        merged.append(f"{line} {nxt}")
                        i += 2
                        continue

            # Extra Chapter
            if re.match(r'^Extra\s+Chapter:\s*$', line, flags=re.IGNORECASE):
                if i + 1 < len(lines):
                    nxt = lines[i + 1]
                    if nxt and nxt[0].isupper():
                        merged.append(f"{line} {nxt}")
                        i += 2
                        continue

            merged.append(line)
            i += 1

        return "\n".join(merged)

    @staticmethod
    def protect_standalone_headings(text: str) -> str:
        """
        保护无冒号标题（Prologue/Epilogue）

        Args:
            text: 原始文本

        Returns:
            处理后的文本
        """
        for p in [r'\bPrologue\b', r'\bEpilogue\b']:
            text = re.sub(
                p,
                lambda m: "\n" + m.group(0) + "\n",
                text,
                flags=re.IGNORECASE
            )
        return text

    @staticmethod
    def is_chapter_title(line: str) -> bool:
        """
        判断是否章节标题

        Args:
            line: 单行文本

        Returns:
            是否为章节标题
        """
        return bool(re.match(
            r'^(Prologue|Epilogue|Chapter\s+\d+:|Extra\s+Chapter:)',
            line,
            flags=re.IGNORECASE
        ))

    # =========================
    # 语义拆行
    # =========================

    @staticmethod
    def split_long_sentence_semantically(
        sentence: str,
        min_chars: int = 40,
        max_chars: int = 80
    ) -> List[str]:
        """
        将长句按语义停顿拆行

        Args:
            sentence: 输入句子
            min_chars: 每行最小字符数
            max_chars: 每行最大字符数

        Returns:
            拆分行列表
        """
        parts = re.split(
            r'(?<=[,;:—])\s+'
            r'|(?=\b(?:and|but|or|because|which|that|who|while|although|as|when|if)\b)',
            sentence,
            flags=re.IGNORECASE
        )

        lines = []
        buffer = ""

        for p in parts:
            p = p.strip()
            if not p:
                continue

            candidate = buffer + (" " if buffer else "") + p

            if len(candidate) <= max_chars:
                buffer = candidate
            else:
                if buffer:
                    lines.append(buffer)
                buffer = p

        if buffer:
            lines.append(buffer)

        return lines

    # =========================
    # 主处理流程
    # =========================

    def process(
        self,
        input_txt: str,
        output_txt: str,
        stride: int = 128,
        block_size: int = 256,
        min_chars: int = 40,
        max_chars: int = 80,
        progress_callback: Optional[Callable[[str], None]] = None
    ) -> Path:
        """
        文本语义处理主流程

        Args:
            input_txt: 输入文本文件路径
            output_txt: 输出文本文件路径
            stride: SaT模型步长
            block_size: SaT模型块大小
            min_chars: 语义拆行最小字符数
            max_chars: 语义拆行最大字符数
            progress_callback: 进度回调函数

        Returns:
            输出文件Path对象
        """
        def log(msg: str):
            if progress_callback:
                progress_callback(msg)
            else:
                print(msg)

        log("📖 读取文本...")
        input_file = Path(input_txt)
        if not input_file.exists():
            raise FileNotFoundError(f"输入文件不存在: {input_txt}")

        with open(input_txt, "r", encoding="utf-8") as f:
            raw_text = f.read()

        log("🧹 清洗 PDF / OCR 换行...")
        text = self.clean_pdf_text(raw_text)

        log("— 规范化破折号（em/en dash）...")
        text = self.normalize_dashes(text)

        log("🔧 合并章节标题...")
        text = self.merge_split_chapter_titles(text)
        text = self.protect_standalone_headings(text)

        log(f"🧠 加载 SaT 模型: {self.model_name}")
        sat = self._get_model()

        log("✂️ SaT 句级分割...")
        sentences = sat.split(
            text,
            treat_newline_as_space=False,
            stride=stride,
            block_size=block_size,
            weighting="hat"
        )

        log("🧩 语义级拆行（跳过标题）...")
        final_lines = []

        for s in sentences:
            s= s.strip()
            if not s:
                continue

            if self.is_chapter_title(s):
                final_lines.append(s)
                continue

            sub_lines = self.split_long_sentence_semantically(
                s,
                min_chars=min_chars,
                max_chars=max_chars
            )
            final_lines.extend(sub_lines)

        log(f"✅ 最终输出行数：{len(final_lines)}")

        log("💾 写入输出文件...")
        output_file = Path(output_txt)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        with open(output_txt, "w", encoding="utf-8") as f:
            for line in final_lines:
                f.write(line.strip() + "\n")

        log(f"🎉 完成！输出：{output_file}")
        return output_file

    def process_text(
        self,
        text: str,
        min_chars: int = 40,
        max_chars: int = 80
    ) -> List[str]:
        """
        直接处理文本内容（不使用SaT模型）

        Args:
            text: 原始文本
            min_chars: 语义拆行最小字符数
            max_chars: 语义拆行最大字符数

        Returns:
            处理后的行列表
        """
        # 清洗
        text = self.clean_pdf_text(text)
        text = self.normalize_dashes(text)

        # 简单按句子分割（使用常见标点）
        sentences = re.split(r'(?<=[.!?])\s+', text)

        final_lines = []
        for s in sentences:
            s = s.strip()
            if not s:
                continue

            if self.is_chapter_title(s):
                final_lines.append(s)
                continue

            sub_lines = self.split_long_sentence_semantically(
                s,
                min_chars=min_chars,
                max_chars=max_chars
            )
            final_lines.extend(sub_lines)

        return final_lines
