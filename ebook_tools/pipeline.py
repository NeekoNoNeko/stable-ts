# -*- coding: utf-8 -*-
"""
电子书处理流水线

功能：整合所有模块，提供端到端的电子书处理流程

示例：
    from ebook_tools import Pipeline

    pipeline = Pipeline(
        pdf_path="book.pdf",
        audio_path="book.mp3",
        output_dir="./output"
    )
    pipeline.run()

    # 使用自定义配置
    pipeline = Pipeline(
        pdf_path="book.pdf",
        audio_path="book.mp3",
        output_dir="./output",
        watermark="My Watermark",  # 自定义水印
        sat_model="sat-3l-sm",      # 自定义SaT模型
        whisper_model="base"        # 自定义Whisper模型
    )
    pipeline.run()
"""

import os
from pathlib import Path
from typing import Optional, List, Dict, Callable, Tuple


class Pipeline:
    """
    电子书处理流水线

    整合PDF处理、章节分割、文本处理、语音对齐、EPUB生成等功能，
    提供端到端的电子书处理流程。

    典型工作流程：
    1. PDF → 清洗文本
    2. 清洗文本 → 分割章节
    3. 章节文本 → 语义分割
    4. 语义文本 + 音频 → SRT字幕
    5. SRT → EPUB (XHTML + SMIL)
    """

    def __init__(
        self,
        pdf_path: Optional[str] = None,
        audio_path: Optional[str] = None,
        output_dir: str = "./output",
        # PDF处理配置
        watermark: Optional[str] = "Goldenagato | mp4directs.com",
        # 章节分割配置
        toc_keywords: Optional[List[str]] = None,
        # 文本处理配置
        sat_model: str = "sat-3l-sm",
        sat_stride: int = 128,
        sat_block_size: int = 256,
        # 语音对齐配置
        whisper_model: str = "base",
        max_pause_duration: float = 0.3,
        # EPUB配置
        paragraph_gap: float = 1.0,
        # 回调函数
        progress_callback: Optional[Callable[[str], None]] = None
    ):
        """
        初始化流水线

        Args:
            pdf_path: PDF文件路径（可选，如果不提供则需要手动设置各阶段输入）
            audio_path: 音频文件路径（可选，用于语音对齐）
            output_dir: 输出目录
            watermark: PDF水印关键字（设为None则不剔除）
            toc_keywords: 目录关键字列表
            sat_model: SaT模型名称
            sat_stride: SaT模型步长
            sat_block_size: SaT模型块大小
            whisper_model: Whisper模型大小
            max_pause_duration: 语音对齐分行停顿时长
            paragraph_gap: EPUB段落合并最大时间间隔
            progress_callback: 进度回调函数
        """
        self.pdf_path = pdf_path
        self.audio_path = audio_path
        self.output_dir = Path(output_dir)

        # 配置
        self.watermark = watermark
        self.toc_keywords = toc_keywords
        self.sat_model = sat_model
        self.sat_stride = sat_stride
        self.sat_block_size = sat_block_size
        self.whisper_model = whisper_model
        self.max_pause_duration = max_pause_duration
        self.paragraph_gap = paragraph_gap
        self.progress_callback = progress_callback

        # 内部状态
        self._cleaned_text_path: Optional[Path] = None
        self._chapters_dir: Optional[Path] = None
        self._sentences_dir: Optional[Path] = None
        self._srt_dir: Optional[Path] = None
        self._epub_dir: Optional[Path] = None

    def _log(self, message: str):
        """日志输出"""
        if self.progress_callback:
            self.progress_callback(message)
        else:
            print(message)

    def _setup_dirs(self):
        """创建输出目录结构"""
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self._cleaned_text_path = self.output_dir / "cache" / "book_cleaned.txt"
        self._chapters_dir = self.output_dir / "cache" / "chapters"
        self._sentences_dir = self.output_dir / "cache" / "sentence"
        self._srt_dir = self.output_dir / "cache" / "srt"
        self._epub_dir = self.output_dir / "epub"

        for dir_path in [self._chapters_dir, self._sentences_dir, self._srt_dir, self._epub_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)

    # =========================
    # 阶段1: PDF转文本
    # =========================

    def step1_pdf_to_text(
        self,
        pdf_path: Optional[str] = None,
        output_path: Optional[str] = None
    ) -> Path:
        """
        阶段1: PDF转清洗文本

        Args:
            pdf_path: PDF文件路径（使用初始化设置或自定义）
            output_path: 输出文件路径

        Returns:
            输出文件Path对象
        """
        from .pdf_processor import PDFProcessor

        source = pdf_path or self.pdf_path
        if not source:
            raise ValueError("PDF路径未设置")

        output = output_path or self._cleaned_text_path
        if not output:
            raise ValueError("输出路径未设置")

        self._log("📄 阶段1: PDF转文本")

        processor = PDFProcessor(pdf_path=source, watermark=self.watermark)
        result = processor.extract(str(output))

        return result

    # =========================
    # 阶段2: 章节分割
    # =========================

    def step2_split_chapters(
        self,
        input_path: Optional[str] = None
    ) -> List[Path]:
        """
        阶段2: 分割章节

        Args:
            input_path: 输入文本路径（使用阶段1输出或自定义）

        Returns:
            章节文件路径列表
        """
        from .chapter_splitter import ChapterSplitter

        source = input_path or self._cleaned_text_path
        if not source or not Path(source).exists():
            raise FileNotFoundError(f"输入文件不存在: {source}")

        self._log("📑 阶段2: 章节分割")

        splitter = ChapterSplitter(
            input_file=str(source),
            output_dir=str(self._chapters_dir),
            toc_keywords=self.toc_keywords
        )
        chapters = splitter.split()

        return chapters

    # =========================
    # 阶段3: 语义分割
    # =========================

    def step3_semantic_split(
        self,
        chapter_path: str,
        output_path: Optional[str] = None
    ) -> Path:
        """
        阶段3: 语义分割（SaT句级分割）

        Args:
            chapter_path: 章节文件路径
            output_path: 输出文件路径

        Returns:
            输出文件Path对象
        """
        from .text_processor import TextProcessor

        self._log("📝 阶段3: 语义分割")

        processor = TextProcessor(model_name=self.sat_model)
        result = processor.process(
            input_txt=chapter_path,
            output_txt=output_path or str(self._sentences_dir / Path(chapter_path).name),
            stride=self.sat_stride,
            block_size=self.sat_block_size,
            progress_callback=self._log
        )

        return result

    def process_all_chapters(
        self,
        chapter_paths: Optional[List[str]] = None
    ) -> List[Path]:
        """
        处理所有章节

        Args:
            chapter_paths: 章节文件路径列表（默认使用阶段2输出）

        Returns:
            处理后的文件路径列表
        """
        from .text_processor import TextProcessor

        sources = chapter_paths or [
            str(f) for f in self._chapters_dir.glob("*.txt")
        ]

        if not sources:
            raise FileNotFoundError("没有找到章节文件")

        self._log(f"📝 阶段3: 语义分割 ({len(sources)} 个章节)")

        processor = TextProcessor(model_name=self.sat_model)
        results = []

        for i, chapter_path in enumerate(sources, 1):
            self._log(f"  处理 {i}/{len(sources)}: {Path(chapter_path).name}")
            output_path = self._sentences_dir / Path(chapter_path).name
            result = processor.process(
                input_txt=chapter_path,
                output_txt=str(output_path),
                stride=self.sat_stride,
                block_size=self.sat_block_size,
                progress_callback=lambda x: None  # 静默处理
            )
            results.append(result)

        self._log(f"✅ 完成 {len(results)} 个章节的语义分割")
        return results

    # =========================
    # 阶段4: 语音对齐
    # =========================

    def step4_align_speech(
        self,
        sentence_path: str,
        audio_path: Optional[str] = None,
        output_path: Optional[str] = None
    ) -> Path:
        """
        阶段4: 语音对齐（生成SRT）

        Args:
            sentence_path: 语义分割后的文本文件路径
            audio_path: 音频文件路径
            output_path: 输出SRT文件路径

        Returns:
            输出文件Path对象
        """
        from .speech_aligner import SpeechAligner

        audio = audio_path or self.audio_path
        if not audio:
            raise ValueError("音频路径未设置")

        self._log("🎵 阶段4: 语音对齐")

        aligner = SpeechAligner(model_size=self.whisper_model)
        result = aligner.align(
            audio_file=str(audio),
            text_file=sentence_path,
            output_file=output_path or str(self._srt_dir / Path(sentence_path).with_suffix(".srt").name),
            max_pause_duration=self.max_pause_duration,
            progress_callback=self._log
        )

        return result

    def align_all_chapters(
        self,
        sentence_paths: Optional[List[str]] = None,
        audio_path: Optional[str] = None
    ) -> List[Path]:
        """
        对齐所有章节

        Args:
            sentence_paths: 语义分割文件列表（默认使用阶段3输出）
            audio_path: 音频文件路径

        Returns:
            SRT文件路径列表
        """
        from .speech_aligner import SpeechAligner

        sources = sentence_paths or [
            str(f) for f in self._sentences_dir.glob("*.txt")
        ]

        if not sources:
            raise FileNotFoundError("没有找到语义分割文件")

        audio = audio_path or self.audio_path
        if not audio:
            raise ValueError("音频路径未设置")

        self._log(f"🎵 阶段4: 语音对齐 ({len(sources)} 个章节)")

        aligner = SpeechAligner(model_size=self.whisper_model)
        results = []

        for i, sentence_path in enumerate(sources, 1):
            self._log(f"  对齐 {i}/{len(sources)}: {Path(sentence_path).name}")
            output_path = self._srt_dir / Path(sentence_path).with_suffix(".srt").name
            result = aligner.align(
                audio_file=str(audio),
                text_file=sentence_path,
                output_file=str(output_path),
                max_pause_duration=self.max_pause_duration,
                progress_callback=lambda x: None
            )
            results.append(result)

        self._log(f"✅ 完成 {len(results)} 个章节的语音对齐")
        return results

    # =========================
    # 阶段5: EPUB生成
    # =========================

    def step5_create_epub(
        self,
        srt_path: str,
        audio_filename: Optional[str] = None,
        output_dir: Optional[str] = None
    ) -> Tuple[Path, Path]:
        """
        阶段5: 生成EPUB（XHTML + SMIL）

        Args:
            srt_path: SRT文件路径
            audio_filename: EPUB内部的音频文件名
            output_dir: 输出目录

        Returns:
            (xhtml_path, smil_path)
        """
        from .epub_converter import EPUBConverter

        audio = audio_filename or (Path(self.audio_path).name if self.audio_path else "audio.mp3")

        self._log("📚 阶段5: 生成EPUB")

        converter = EPUBConverter(srt_file=srt_path, audio_file=audio)
        xhtml_path, smil_path = converter.convert(
            srt_file=srt_path,
            audio_file=audio,
            output_dir=output_dir or self._epub_dir,
            max_gap=self.paragraph_gap,
            progress_callback=self._log
        )

        return xhtml_path, smil_path

    def create_all_epubs(
        self,
        srt_paths: Optional[List[str]] = None,
        audio_filename: Optional[str] = None
    ) -> List[Tuple[Path, Path]]:
        """
        生成所有章节的EPUB

        Args:
            srt_paths: SRT文件列表（默认使用阶段4输出）
            audio_filename: EPUB内部的音频文件名

        Returns:
            [(xhtml_path, smil_path), ...]
        """
        from .epub_converter import EPUBConverter

        sources = srt_paths or [str(f) for f in self._srt_dir.glob("*.srt")]

        if not sources:
            raise FileNotFoundError("没有找到SRT文件")

        audio = audio_filename or (Path(self.audio_path).name if self.audio_path else "audio.mp3")

        self._log(f"📚 阶段5: 生成EPUB ({len(sources)} 个章节)")

        converter = EPUBConverter(audio_file=audio)
        results = []

        for i, srt_path in enumerate(sources, 1):
            self._log(f"  生成 {i}/{len(sources)}: {Path(srt_path).name}")
            xhtml_path, smil_path = converter.convert(
                srt_file=srt_path,
                audio_file=audio,
                output_dir=str(self._epub_dir),
                max_gap=self.paragraph_gap,
                progress_callback=lambda x: None
            )
            results.append((xhtml_path, smil_path))

        self._log(f"✅ 完成 {len(results)} 个EPUB文件")
        return results

    # =========================
    # 完整流水线
    # =========================

    def run(
        self,
        skip_steps: Optional[List[int]] = None,
        end_step: Optional[int] = None,
        chapter_indices: Optional[List[int]] = None
    ) -> Dict:
        """
        运行完整流水线

        Args:
            skip_steps: 跳过的阶段列表 [1, 2, 3, 4, 5]
            end_step: 运行到的阶段（1-5），默认运行到5
            chapter_indices: 要处理的章节索引（从1开始），默认处理所有

        Returns:
            流水线运行结果摘要
        """
        self._setup_dirs()

        skip_steps = skip_steps or []
        if end_step is None:
            end_step = 5

        results = {
            "pdf_path": self.pdf_path,
            "audio_path": self.audio_path,
            "output_dir": str(self.output_dir),
            "steps_completed": []
        }

        try:
            # 阶段1: PDF转文本
            if 1 not in skip_steps and end_step >= 1:
                self._log("=" * 50)
                self._log("开始电子书处理流水线")
                self._log("=" * 50)

                cleaned = self.step1_pdf_to_text()
                results["cleaned_text"] = str(cleaned)
                results["steps_completed"].append(1)

            # 阶段2: 章节分割
            if 2 not in skip_steps and end_step >= 2:
                self._log("-" * 50)
                chapters = self.step2_split_chapters()
                results["chapters"] = [str(c) for c in chapters]
                results["steps_completed"].append(2)

            # 阶段3: 语义分割
            if 3 not in skip_steps and end_step >= 3:
                self._log("-" * 50)
                sentences = self.process_all_chapters()
                results["sentences"] = [str(s) for s in sentences]
                results["steps_completed"].append(3)

            # 阶段4: 语音对齐
            if 4 not in skip_steps and end_step >= 4:
                if not self.audio_path:
                    self._log("⚠️ 跳过阶段4: 音频路径未设置")
                else:
                    self._log("-" * 50)
                    srts = self.align_all_chapters()
                    results["srts"] = [str(s) for s in srts]
                    results["steps_completed"].append(4)

            # 阶段5: EPUB生成
            if 5 not in skip_steps and end_step >= 5:
                if not results.get("srts"):
                    self._log("⚠️ 跳过阶段5: 没有SRT文件")
                else:
                    self._log("-" * 50)
                    epubs = self.create_all_epubs()
                    results["epubs"] = [(str(x), str(s)) for x, s in epubs]
                    results["steps_completed"].append(5)

            self._log("=" * 50)
            self._log("🎉 流水线完成！")
            self._log("=" * 50)

        except Exception as e:
            self._log(f"❌ 错误: {str(e)}")
            raise

        return results

    def run_single_chapter(
        self,
        chapter_index: int = 1
    ) -> Dict:
        """
        处理单个章节（端到端）

        适用于调试或处理特定章节

        Args:
            chapter_index: 章节索引（从1开始）

        Returns:
            处理结果
        """
        self._setup_dirs()

        results = {"chapter_index": chapter_index}

        # 获取章节文件
        chapter_files = sorted(self._chapters_dir.glob("*.txt"))
        if chapter_index > len(chapter_files):
            raise IndexError(f"章节索引超出范围: {chapter_index} > {len(chapter_files)}")

        chapter_path = chapter_files[chapter_index - 1]
        chapter_name = chapter_path.stem

        self._log(f"处理章节: {chapter_name}")

        # 阶段3: 语义分割
        sentence_path = self._sentences_dir / f"{chapter_name}.txt"
        self.step3_semantic_split(str(chapter_path), str(sentence_path))
        results["sentence_path"] = str(sentence_path)

        # 阶段4: 语音对齐
        if self.audio_path:
            srt_path = self._srt_dir / f"{chapter_name}.srt"
            self.step4_align_speech(str(sentence_path), str(self.audio_path), str(srt_path))
            results["srt_path"] = str(srt_path)

            # 阶段5: EPUB生成
            audio_filename = Path(self.audio_path).name if self.audio_path else "audio.mp3"
            xhtml_path, smil_path = self.step5_create_epub(
                str(srt_path),
                audio_filename=audio_filename
            )
            results["xhtml_path"] = str(xhtml_path)
            results["smil_path"] = str(smil_path)

        return results
