# -*- coding: utf-8 -*-
"""
章节分割器模块

功能：根据目录识别电子书章节并分割为独立文件

依赖：标准库（re, os, pathlib）

示例：
    from ebook_tools import ChapterSplitter

    splitter = ChapterSplitter(
        input_file="book_cleaned.txt",
        output_dir="./chapters"
    )
    chapters = splitter.split()
"""

import re
import os
from pathlib import Path
from typing import List, Tuple, Optional, Dict


class ChapterSplitter:
    """
    章节分割器

    根据目录（Table of Contents）识别章节标题，
    在正文中定位并分割各章节内容。
    """

    def __init__(
        self,
        input_file: str,
        output_dir: str = "./chapters",
        toc_keywords: Optional[List[str]] = None
    ):
        """
        初始化章节分割器

        Args:
            input_file: 输入文本文件路径
            output_dir: 章节输出目录
            toc_keywords: 目录关键字列表，用于识别目录开始位置
        """
        self.input_file = Path(input_file)
        self.output_dir = Path(output_dir)
        self.toc_keywords = toc_keywords or ["Table of Contents", "Contents"]

    def _find_toc_start(self, lines: List[str]) -> Optional[int]:
        """查找目录开始位置"""
        for i, line in enumerate(lines):
            if line.strip().lower() in {k.lower() for k in self.toc_keywords}:
                return i
        return None

    def _extract_chapters_from_toc(self, lines: List[str], toc_start: int) -> List[Tuple[str, Optional[str]]]:
        """
        从目录中提取章节信息

        Returns:
            章节列表，每个元素为(chapter_id, title)
        """
        toc_block = lines[toc_start: toc_start + 200]
        chapters = []
        seen_ids = set()

        for line in toc_block:
            line = line.strip()

            # Prologue
            if line == "Prologue":
                if "Prologue" not in seen_ids:
                    chapters.append(("Prologue", None))
                    seen_ids.add("Prologue")
                continue

            # Chapter N
            m = re.match(r'^Chapter\s+(\d+):\s*(.+)$', line)
            if m:
                num, title = m.groups()
                chap_id = f"Chapter {num}"
                if chap_id not in seen_ids:
                    chapters.append((chap_id, title))
                    seen_ids.add(chap_id)
                continue

            # Extra Chapter
            m = re.match(r'^Extra\s+Chapter:\s*(.+)$', line)
            if m:
                chap_id = "Extra Chapter"
                title = m.group(1)
                if chap_id not in seen_ids:
                    chapters.append((chap_id, title))
                    seen_ids.add(chap_id)

        return chapters

    def _find_chapter_position(
        self,
        text: str,
        chapter_id: str,
        title: Optional[str]
    ) -> Optional[int]:
        """
        在正文中查找章节位置

        Args:
            text: 全文文本
            chapter_id: 章节ID（如"Chapter 1"）
            title: 章节标题

        Returns:
            章节起始位置，未找到返回None
        """
        if chapter_id == "Prologue":
            pattern = r'^\s*Prologue\s*$'
            matches = list(re.finditer(pattern, text, re.MULTILINE))

            # 取最后一个后面有正文的
            for m in reversed(matches):
                if text[m.end():].strip():
                    return m.start()
            return None

        if chapter_id.startswith("Chapter"):
            pattern = (
                rf'^\s*{re.escape(chapter_id)}\s*:?\s*\n+'
                rf'\s*{re.escape(title)}\s*$'
            )
        else:  # Extra Chapter
            pattern = (
                r'^\s*Extra\s+Chapter\s*:?\s*\n+'
                rf'\s*{re.escape(title)}\s*$'
            )

        matches = list(re.finditer(pattern, text, re.MULTILINE))
        if matches:
            return matches[-1].start()

        return None

    def split(self) -> List[Path]:
        """
        执行章节分割

        Returns:
            生成的章节文件路径列表
        """
        if not self.input_file.exists():
            raise FileNotFoundError(f"输入文件不存在: {self.input_file}")

        # 读取全文
        with open(self.input_file, "r", encoding="utf-8") as f:
            text = f.read()

        lines = text.splitlines()

        # 定位目录
        toc_start = self._find_toc_start(lines)
        if toc_start is None:
            raise RuntimeError("未找到 Table of Contents")

        # 提取章节
        chapters = self._extract_chapters_from_toc(lines, toc_start)
        if not chapters:
            raise RuntimeError("目录中未识别到章节")

        print(f"[INFO] 目录识别到 {len(chapters)} 个章节")

        # 查找章节位置
        chapter_pos = []
        for chap_id, title in chapters:
            pos = self._find_chapter_position(text, chap_id, title)
            if pos is not None:
                full_title = f"{chap_id} {title}" if title else chap_id
                chapter_pos.append((full_title, pos))
            else:
                print(f"[WARN] 正文未匹配到: {chap_id} {title}")

        # 分割并保存
        chapter_pos.sort(key=lambda x: x[1])
        self.output_dir.mkdir(parents=True, exist_ok=True)

        output_files = []
        for i, (title, start) in enumerate(chapter_pos):
            end = chapter_pos[i + 1][1] if i + 1 < len(chapter_pos) else len(text)
            content = text[start:end].strip()

            safe = re.sub(r'[\\/:*?"<>|]', '', title)
            fname = f"x{i+1:02d}_{safe}.txt"

            output_path = self.output_dir / fname
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(content)

            print(f"[OK] 输出 {fname}")
            output_files.append(output_path)

        return output_files

    def get_chapter_list(self) -> List[Dict]:
        """
        获取章节列表（不分割文件）

        Returns:
            章节信息列表，每个元素包含id、title、position
        """
        if not self.input_file.exists():
            raise FileNotFoundError(f"输入文件不存在: {self.input_file}")

        with open(self.input_file, "r", encoding="utf-8") as f:
            text = f.read()

        lines = text.splitlines()
        toc_start = self._find_toc_start(lines)
        if toc_start is None:
            raise RuntimeError("未找到 Table of Contents")

        chapters = self._extract_chapters_from_toc(lines, toc_start)
        chapter_list = []

        for chap_id, title in chapters:
            pos = self._find_chapter_position(text, chap_id, title)
            full_title = f"{chap_id} {title}" if title else chap_id
            chapter_list.append({
                "id": chap_id,
                "title": full_title,
                "position": pos
            })

        return chapter_list
