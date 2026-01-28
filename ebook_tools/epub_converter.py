# -*- coding: utf-8 -*-
"""
EPUB转换器模块

功能：SRT字幕转EPUB3 XHTML + SMIL（Media Overlay）

依赖：标准库（re, html, pathlib）

示例：
    from ebook_tools import EPUBConverter

    converter = EPUBConverter(
        srt_file="subtitles.srt",
        audio_file="audio.mp3"
    )
    converter.convert("output.xhtml")
"""

import re
import html
from pathlib import Path
from typing import List, Dict, Tuple, Optional


class EPUBConverter:
    """
    EPUB转换器

    将SRT字幕文件转换为EPUB3兼容的XHTML + SMIL格式，
    支持EPUB Media Overlay（语音同步阅读）功能。
    """

    def __init__(
        self,
        srt_file: Optional[str] = None,
        audio_file: Optional[str] = None
    ):
        """
        初始化EPUB转换器

        Args:
            srt_file: SRT文件路径（可选，可后续设置）
            audio_file: 音频文件名（EPUB内部的Audio目录下的文件名）
        """
        self.srt_file = Path(srt_file) if srt_file else None
        self.audio_file = audio_file

    # =========================
    # SRT解析
    # =========================

    @staticmethod
    def parse_srt(srt_text: str) -> List[Dict]:
        """
        解析SRT文本

        Args:
            srt_text: SRT文件内容

        Returns:
            字幕条目列表，每个条目包含start、end、text
        """
        blocks = re.split(r'\n{2,}', srt_text.strip())
        items = []

        for b in blocks:
            lines = b.strip().splitlines()
            if len(lines) < 3:
                continue

            time_line = lines[1].strip()
            text = ' '.join(lines[2:]).strip()

            m = re.match(
                r'(\d\d):(\d\d):(\d\d),(\d\d\d)\s*-->\s*'
                r'(\d\d):(\d\d):(\d\d),(\d\d\d)',
                time_line
            )
            if not m:
                continue

            sh, sm, ss, sms, eh, em, es, ems = m.groups()
            start = f'{sh}:{sm}:{ss}.{sms}'
            end = f'{eh}:{em}:{es}.{ems}'

            items.append({
                'start': start,
                'end': end,
                'text': html.escape(text)
            })

        return items

    @staticmethod
    def parse_srt_file(srt_path: str) -> List[Dict]:
        """
        从文件解析SRT

        Args:
            srt_path: SRT文件路径

        Returns:
            字幕条目列表
        """
        srt_text = Path(srt_path).read_text(encoding='utf-8')
        return EPUBConverter.parse_srt(srt_text)

    # =========================
    # 段落合并
    # =========================

    @staticmethod
    def sentences_to_paragraphs(
        items: List[Dict],
        max_gap: float = 1.0
    ) -> List[Dict]:
        """
        把连续句子合并为自然段

        Args:
            items: 字幕条目列表
            max_gap: 最大时间间隔（秒），超过则切段

        Returns:
            段落列表，每个段落包含start、end、texts
        """
        paragraphs = []
        cur = None

        def to_sec(time_str: str) -> float:
            """将时间字符串转换为秒"""
            h, m, s = time_str.split(':')
            return int(h) * 3600 + int(m) * 60 + float(s)

        for it in items:
            if cur is None:
                cur = {
                    'start': it['start'],
                    'end': it['end'],
                    'texts': [it['text']]
                }
                continue

            gap = to_sec(it['start']) - to_sec(cur['end'])

            if gap <= max_gap:
                cur['end'] = it['end']
                cur['texts'].append(it['text'])
            else:
                paragraphs.append(cur)
                cur = {
                    'start': it['start'],
                    'end': it['end'],
                    'texts': [it['text']]
                }

        if cur:
            paragraphs.append(cur)

        return paragraphs

    # =========================
    # XHTML/SMIL构建
    # =========================

    def build_xhtml_smil(
        self,
        paragraphs: List[Dict],
        stem: Optional[str] = None
    ) -> Tuple[str, str]:
        """
        构建XHTML和SMIL内容

        Args:
            paragraphs: 段落列表
            stem: 文件stem（不含扩展名）

        Returns:
            (xhtml_content, smil_content)
        """
        if not stem:
            stem = "chapter"

        # XHTML
        xhtml_ps = []
        for i, p in enumerate(paragraphs, 1):
            text = ' '.join(p['texts'])
            xhtml_ps.append(f'<p id="p{i}">{text}</p>')

        xhtml = f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml">
<head>
  <title>{stem}</title>
</head>
<body>
{chr(10).join(xhtml_ps)}
</body>
</html>'''

        # SMIL（连续时间轴）
        audio_file = self.audio_file or "audio.mp3"

        smil_pars = []
        prev_end = None

        for i, p in enumerate(paragraphs, 1):
            begin = prev_end or p['start']
            end = p['end']
            prev_end = end

            smil_pars.append(f'''      <par>
        <text src="../Text/{stem}.xhtml#p{i}"/>
        <audio src="../Audio/{audio_file}"
               clipBegin="{begin}"
               clipEnd="{end}"/>
      </par>''')

        smil = f'''<?xml version="1.0" encoding="utf-8"?>
<smil xmlns="http://www.w3.org/ns/SMIL" version="3.0"
      xmlns:epub="http://www.idpf.org/2007/ops">
  <body>
    <seq epub:textref="../Text/{stem}.xhtml"
         epub:type="bodymatter chapter">
{chr(10).join(smil_pars)}
    </seq>
  </body>
</smil>'''

        return xhtml, smil

    # =========================
    # 主转换流程
    # =========================

    def convert(
        self,
        srt_file: Optional[str] = None,
        audio_file: Optional[str] = None,
        output_dir: str = "./epub",
        max_gap: float = 1.0,
        progress_callback: Optional[callable] = None
    ) -> Tuple[Path, Path]:
        """
        执行SRT到EPUB的转换

        Args:
            srt_file: SRT文件路径（覆盖初始化设置）
            audio_file: 音频文件名（覆盖初始化设置）
            output_dir: 输出目录
            max_gap: 段落合并最大时间间隔
            progress_callback: 进度回调函数

        Returns:
            (xhtml_path, smil_path)
        """
        def log(msg: str):
            if progress_callback:
                progress_callback(msg)
            else:
                print(msg)

        # 确定输入文件
        srt_path = Path(srt_file) if srt_file else self.srt_file
        if srt_path is None or not srt_path.exists():
            raise FileNotFoundError("SRT文件未设置或不存在")

        # 确定音频文件
        audio = audio_file or self.audio_file
        if audio:
            self.audio_file = audio

        # 解析SRT
        log(f"📖 解析SRT文件: {srt_path}")
        srt_text = srt_path.read_text(encoding='utf-8')
        items = self.parse_srt(srt_text)

        if not items:
            raise ValueError("SRT文件解析失败，未找到有效字幕")

        log(f"📝 解析到 {len(items)} 条字幕")

        # 合并为段落
        paragraphs = self.sentences_to_paragraphs(items, max_gap=max_gap)
        log(f"📦 合并为 {len(paragraphs)} 个段落")

        # 构建XHTML和SMIL
        stem = srt_path.stem
        xhtml_content, smil_content = self.build_xhtml_smil(paragraphs, stem)

        # 保存文件
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        xhtml_path = output_dir / f"{stem}.xhtml"
        smil_path = output_dir / f"{stem}.smil"

        xhtml_path.write_text(xhtml_content, encoding='utf-8')
        smil_path.write_text(smil_content, encoding='utf-8')

        log(f"✅ 完成：{xhtml_path.name} / {smil_path.name}")
        log(f"段落数：{len(paragraphs)}")

        return xhtml_path, smil_path

    def convert_content(
        self,
        srt_content: str,
        stem: str = "chapter",
        audio_file: Optional[str] = None,
        max_gap: float = 1.0
    ) -> Tuple[str, str]:
        """
        直接转换SRT内容（不读文件）

        Args:
            srt_content: SRT文本内容
            stem: 文件stem
            audio_file: 音频文件名
            max_gap: 段落合并最大时间间隔

        Returns:
            (xhtml_content, smil_content)
        """
        if audio_file:
            self.audio_file = audio_file

        items = self.parse_srt(srt_content)
        paragraphs = self.sentences_to_paragraphs(items, max_gap=max_gap)
        return self.build_xhtml_smil(paragraphs, stem)
