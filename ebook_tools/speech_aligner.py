# -*- coding: utf-8 -*-
"""
语音对齐器模块

功能：使用Whisper模型进行语音-文本对齐，生成SRT字幕

依赖：stable-whisper

示例：
    from ebook_tools import SpeechAligner

    aligner = SpeechAligner(model_size="base")
    aligner.align(
        audio_file="audio.mp3",
        text_file="sentences.txt",
        output_file="subtitles.srt"
    )
"""

import re
from pathlib import Path
from typing import List, Dict, Optional, Tuple


class SpeechAligner:
    """
    语音对齐器

    使用stable-whisper模型进行强制对齐（forced alignment），
    将文本与语音时间戳匹配，生成SRT格式字幕。
    """

    def __init__(self, model_size: str = "base"):
        """
        初始化语音对齐器

        Args:
            model_size: Whisper模型大小（tiny, base, small, medium, large）
        """
        self.model_size = model_size
        self._model = None

    def _get_model(self):
        """懒加载Whisper模型"""
        if self._model is None:
            try:
                import stable_whisper
                self._model = stable_whisper.load_model(self.model_size)
            except ImportError:
                raise ImportError(
                    "需要安装 stable-whisper: pip install stable-whisper"
                )
        return self._model

    # =========================
    # 基础工具函数
    # =========================

    @staticmethod
    def normalize_word(word: str) -> str:
        """
        标准化单个单词：小写，只保留字母数字和撇号

        Args:
            word: 原始单词

        Returns:
            标准化后的单词
        """
        word = word.lower()
        word = re.sub(r"[^a-z0-9']", "", word)
        return word

    @staticmethod
    def sec_to_srt_time(seconds: float) -> str:
        """
        将秒级时间转换为SRT格式时间 (hh:mm:ss,SSS)

        Args:
            seconds: 秒数

        Returns:
            SRT时间格式字符串
        """
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        millis = int((seconds - int(seconds)) * 1000)
        return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"

    # =========================
    # 节奏分行
    # =========================

    @staticmethod
    def rhythm_split(word_stream: List[Dict], max_pause_duration: float = 0.3) -> List[str]:
        """
        根据停顿时间将文本按节奏分行

        Args:
            word_stream: 单词流，每个元素包含word、start、end
            max_pause_duration: 最大停顿时长（秒），超过则分行

        Returns:
            按节奏分行的文本列表
        """
        lines = []
        buffer = []

        for i in range(len(word_stream)):
            current_word = word_stream[i]
            buffer.append(current_word['word'])

            if i + 1 < len(word_stream):
                next_word = word_stream[i + 1]
                time_diff = next_word['start'] - current_word['end']
                if time_diff > max_pause_duration:
                    lines.append(" ".join(buffer))
                    buffer = []
            else:
                lines.append(" ".join(buffer))

        return lines

    @staticmethod
    def split_into_words(text: str) -> List[str]:
        """
        将文本拆分为单词列表，正确处理标点符号

        Args:
            text: 原始文本

        Returns:
            单词列表
        """
        text = text.lower()
        text = re.sub(r"[^a-z0-9'\s]", "", text)
        words = [w.strip() for w in text.split() if w.strip()]
        return words

    # =========================
    # 子序列查找
    # =========================

    def find_subsequence(
        self,
        word_stream: List[Dict],
        target_words: List[str],
        start_idx: int = 0
    ) -> Tuple[Optional[int], Optional[int]]:
        """
        在word_stream中查找target_words子序列

        允许word_stream中有额外的空字符串（被过滤的标点）

        Args:
            word_stream: 单词流
            target_words: 目标单词列表
            start_idx: 起始搜索位置

        Returns:
            (start_idx, end_idx) 或 (None, None)
        """
        if not target_words:
            return None, None

        # 预标准化目标词
        target_normalized = [self.normalize_word(w) for w in target_words]
        target_normalized = [w for w in target_normalized if w]

        if not target_normalized:
            return None, None

        n_target = len(target_normalized)
        n_stream = len(word_stream)

        i = start_idx
        while i < n_stream:
            stream_pos = i
            target_pos = 0
            match_start = None
            match_end = None

            while stream_pos < n_stream and target_pos < n_target:
                stream_word = self.normalize_word(word_stream[stream_pos]['word'])

                # 跳过空字符串
                if not stream_word:
                    stream_pos += 1
                    continue

                if stream_word == target_normalized[target_pos]:
                    if target_pos == 0:
                        match_start = stream_pos
                    if target_pos == n_target - 1:
                        match_end = stream_pos
                        return match_start, match_end
                    target_pos += 1
                    stream_pos += 1
                else:
                    break

            i += 1

        return None, None

    # =========================
    # 主对齐流程
    # =========================

    def align(
        self,
        audio_file: str,
        text_file: str,
        output_file: str,
        max_pause_duration: float = 0.3,
        language: str = "en",
        progress_callback: Optional[callable] = None
    ) -> Path:
        """
        执行语音-文本对齐

        Args:
            audio_file: 音频文件路径
            text_file: 文本文件路径（每行一句）
            output_file: 输出SRT文件路径
            max_pause_duration: 分行最大停顿时长
            language: 音频语言
            progress_callback: 进度回调函数

        Returns:
            输出文件Path对象
        """
        def log(msg: str):
            if progress_callback:
                progress_callback(msg)
            else:
                print(msg)

        audio_path = Path(audio_file)
        text_path = Path(text_file)

        if not audio_path.exists():
            raise FileNotFoundError(f"音频文件不存在: {audio_file}")
        if not text_path.exists():
            raise FileNotFoundError(f"文本文件不存在: {text_file}")

        log("🧠 加载Whisper模型...")
        model = self._get_model()

        log("📖 读取文本文件...")
        with open(text_file, "r", encoding="utf-8") as f:
            lines = [l.strip() for l in f if l.strip()]

        log(f"🎵 对齐 {len(lines)} 行文本与音频...")
        result = model.align(str(audio_path), "\n".join(lines), language=language)

        # 收集所有单词信息
        all_words = []
        for seg in result.segments:
            all_words.extend(seg.words)

        # 转化为可比较的形式
        word_stream = [
            {
                "word": w.word,  # 保留原始单词（含标点）
                "start": w.start,
                "end": w.end,
            }
            for w in all_words
        ]

        log(f"总共对齐了 {len(word_stream)} 个单词")

        # 按节奏分行
        rhythm_lines = self.rhythm_split(word_stream, max_pause_duration)
        log(f"按节奏分成 {len(rhythm_lines)} 行")

        # 生成SRT文件
        srt_index = 1
        cursor = 0
        failed_lines = []

        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_file, "w", encoding="utf-8") as out:
            for line_idx, line in enumerate(rhythm_lines):
                target_words = self.split_into_words(line)

                # 使用模糊匹配查找
                start_idx, end_idx = self.find_subsequence(word_stream, target_words, cursor)

                if start_idx is None:
                    log(f"[WARN] 未匹配到行 #{line_idx}: {line[:50]}...")
                    failed_lines.append((line_idx, line))
                    continue

                start_time = word_stream[start_idx]['start']
                end_time = word_stream[end_idx]['end']
                cursor = end_idx + 1

                # 输出为SRT格式
                out.write(f"{srt_index}\n")
                out.write(f"{self.sec_to_srt_time(start_time)} --> {self.sec_to_srt_time(end_time)}\n")
                out.write(line + "\n\n")
                srt_index += 1

        log(f"✅ SRT字幕文件已生成: {output_path}")
        log(f"成功匹配: {srt_index - 1} 行, 失败: {len(failed_lines)} 行")

        if failed_lines:
            log(f"⚠️ 仍有 {len(failed_lines)} 行未匹配，建议检查原文和音频的差异")

        return output_path

    def align_text(
        self,
        audio_file: str,
        text: str,
        max_pause_duration: float = 0.3,
        language: str = "en"
    ) -> Tuple[List[Dict], List[str]]:
        """
        直接对齐音频和文本内容

        Args:
            audio_file: 音频文件路径
            text: 文本内容（多行）
            max_pause_duration: 分行最大停顿时长
            language: 音频语言

        Returns:
            (word_stream, rhythm_lines)
        """
        model = self._get_model()

        lines = [l.strip() for l in text.split('\n') if l.strip()]
        result = model.align(audio_file, "\n".join(lines), language=language)

        all_words = []
        for seg in result.segments:
            all_words.extend(seg.words)

        word_stream = [
            {"word": w.word, "start": w.start, "end": w.end}
            for w in all_words
        ]

        rhythm_lines = self.rhythm_split(word_stream, max_pause_duration)

        return word_stream, rhythm_lines
