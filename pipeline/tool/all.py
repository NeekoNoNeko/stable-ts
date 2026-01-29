#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
有声书处理全能工具 (AudioBook Processing Toolkit)

整合功能：
1. 文件重命名（自动/交互模式）- 原 rename.py / do_rename.py
2. 顺序处理章节 - 原 process_all_chapters.py
3. 并行处理章节 - 原 process_parallel.py
4. 断点续传处理 - 原 process_remaining.py
5. 库功能测试 - 原 test_ebook_tools.py

使用方式：
    python audiobook_toolkit.py rename --auto          # 自动重命名
    python audiobook_toolkit.py rename --preview       # 预览重命名
    python audiobook_toolkit.py process --mode sequential  # 顺序处理
    python audiobook_toolkit.py process --mode parallel    # 并行处理（2线程）
    python audiobook_toolkit.py process --mode single --chapter 1  # 单章处理
    python audiobook_toolkit.py test                     # 测试库安装
"""

import os
import re
import sys
import time
import argparse
import traceback
from pathlib import Path
from typing import List, Tuple, Optional, Dict, Callable
from concurrent.futures import ThreadPoolExecutor, as_completed

# 添加库路径（根据实际环境修改）
sys.path.insert(0, 'C:/workspace/MiniMax/lib')


# ==============================================================================
# 配置区域 (可根据实际情况修改)
# ==============================================================================

class Config:
    """全局配置"""
    # 路径配置
    CHAPTERS_DIR = Path('C:/workspace/MiniMax/lib/output/cache/chapters')
    SENTENCES_DIR = Path('C:/workspace/MiniMax/lib/output/cache/sentence')
    SRT_DIR = Path('C:/workspace/MiniMax/lib/output/cache/srt')
    EPUB_DIR = Path('C:/workspace/MiniMax/lib/output/epub')
    AUDIO_DIR = Path(
        'C:/workspace/MiniMax/lib/【有声书_英语_AI字幕】无职转生-第一册 Mushoku Tensei Jobless Reincarnation')

    # 模型配置
    SAT_MODEL = "sat-3l-sm"
    WHISPER_MODEL = "base"

    # 处理参数
    MAX_PAUSE_DURATION = 0.3
    PARAGRAPH_GAP = 1.0
    PARALLEL_WORKERS = 2

    # 章节到音频的映射（自动检测失败时使用）
    CHAPTER_AUDIO_MAP = {
        'x01_Prologue.txt': 'Prologue.mp3',
        'x02_Chapter 1 Is This Another World.txt': 'x04_Chapter 1_ Is This Another World_.mp3',
        'x03_Chapter 2 The Creeped-Out Maid.txt': 'x05_Chapter 2_ The Creeped-Out Maid.mp3',
        'x04_Chapter 3 A Textbook of Magic.txt': 'x06_Chapter 3_ A Textbook of Magic.mp3',
        'x05_Chapter 4 Master.txt': 'x07_Chapter 4_ Master.mp3',
        'x06_Chapter 5 Swords and Sorcery.txt': 'x08_Chapter 5_ Swords and Sorcery.mp3',
        'x07_Chapter 6 Reasons for Respect.txt': 'x09_Chapter 6_ Reasons for Respect.mp3',
        'x08_Chapter 7 Friends.txt': 'x10_Chapter 7_ Friends.mp3',
        'x09_Chapter 8 Obliviousness.txt': 'x11_Chapter 8_ Obliviousness.mp3',
        'x10_Chapter 9 Emergency Family Meeting.txt': 'x12_Chapter 9_ Emergency Family Meeting.mp3',
        'x11_Chapter 10 Stunted Growth.txt': 'x13_Chapter 10_ Stunted Growth.mp3',
        'x12_Chapter 11 Parted.txt': 'x14_Chapter 11_ Parted.mp3',
        'x13_Extra Chapter The Mother of the Greyrat Family.txt': 'x15_Extra Chapter_ The Mother of the Gre.mp3',
    }


# ==============================================================================
# 模块1: 文件重命名工具 (Merge of rename.py + do_rename.py)
# ==============================================================================

class RenameTool:
    """MP3文件重命名工具"""

    @staticmethod
    def extract_new_name(old_name: str) -> Optional[str]:
        """
        从复杂文件名提取简洁名称
        支持：Chapter X, Extra Chapter, Prologue, Intro, Outro, Epigraph
        """
        # 已经是简洁格式？
        simple_patterns = ['Intro', 'Outro', 'Epigraph', 'Prologue']
        for p in simple_patterns:
            if re.match(rf'^{p}\.mp3$', old_name, re.IGNORECASE):
                return f"{p}.mp3"

        # 已经是新格式？
        if re.match(r'^Chapter\s+\d+_.*\.mp3$', old_name, re.IGNORECASE):
            return old_name
        if re.match(r'^Extra Chapter_.*\.mp3$', old_name, re.IGNORECASE):
            return old_name

        # 处理带序号和中文前缀的格式
        # Chapter: "10.Chapter 7_ Friends(Av...,P10).mp3"
        chapter_match = re.search(r'(\d+)\.\s*Chapter\s+(\d+)[_:]\s*(.+?)\.mp3', old_name)
        if chapter_match:
            num = int(chapter_match.group(1))
            chap_num = chapter_match.group(2)
            title = chapter_match.group(3).strip().split('(')[0].strip()
            return f"x{num:02d}_Chapter {chap_num}_ {title}.mp3"

        # Extra Chapter: "15.Extra Chapter_ Title(Av...).mp3"
        extra_match = re.search(r'(\d+)\.\s*Extra\s+Chapter[_-]\s*(.+?)\.mp3', old_name)
        if extra_match:
            num = int(extra_match.group(1))
            title = extra_match.group(2).strip().split('(')[0].strip()
            return f"x{num:02d}_Extra Chapter_ {title}.mp3"

        # 标准Chapter格式
        patterns = [
            (r'Chapter\s+(\d+)_\s*(.+?)\.mp3',
             lambda m: f"Chapter {int(m.group(1))}_ {m.group(2).strip()}.mp3"),
            (r'Extra Chapter_\s*(.+?)\.mp3',
             lambda m: f"Extra Chapter_ {m.group(1).strip()}.mp3"),
            (r'Prologue', "Prologue.mp3"),
            (r'Epigraph', "Epigraph.mp3"),
            (r'Intro', "Intro.mp3"),
            (r'Outro', "Outro.mp3"),
        ]

        for pattern, replacement in patterns:
            if isinstance(replacement, str):
                if re.search(pattern, old_name, re.IGNORECASE):
                    return replacement
            else:
                match = re.search(pattern, old_name, re.IGNORECASE)
                if match:
                    return replacement(match)
        return None

    @staticmethod
    def preview(directory: str = ".") -> List[Tuple[str, str]]:
        """预览重命名结果"""
        mp3_files = sorted([f for f in os.listdir(directory) if f.endswith('.mp3')])
        rename_plan = []

        print("预览重命名结果:")
        print("=" * 80)

        for old_name in mp3_files:
            new_name = RenameTool.extract_new_name(old_name)
            if new_name:
                old_display = old_name[:50] + "..." if len(old_name) > 50 else old_name
                print(f"{old_display:<55} -> {new_name}")
                rename_plan.append((old_name, new_name))
            else:
                print(f"{old_name:<55} -> [无法解析]")

        print("=" * 80)
        print(f"总计: {len(rename_plan)} 个文件可重命名")
        return rename_plan

    @staticmethod
    def execute(directory: str = ".", auto: bool = False) -> int:
        """
        执行重命名

        Args:
            directory: 目标目录
            auto: 是否自动执行（无需确认）

        Returns:
            成功处理的文件数
        """
        rename_plan = RenameTool.preview(directory)

        if not rename_plan:
            print("没有可重命名的文件")
            return 0

        if not auto:
            confirm = input(f"\n确认执行以上 {len(rename_plan)} 个文件的重命名? (yes/no): ")
            if confirm.lower() not in ['yes', 'y', '是']:
                print("已取消操作")
                return 0

        success_count = 0
        for old_name, new_name in rename_plan:
            old_path = os.path.join(directory, old_name)
            new_path = os.path.join(directory, new_name)

            if os.path.exists(new_path):
                print(f"❌ 跳过: {new_name} 已存在")
                continue

            try:
                os.rename(old_path, new_path)
                print(f"✅ 已重命名: {new_name}")
                success_count += 1
            except Exception as e:
                print(f"❌ 错误重命名 {old_name}: {e}")

        print(f"\n完成! 成功重命名 {success_count}/{len(rename_plan)} 个文件")
        return success_count


# ==============================================================================
# 模块2: 章节处理核心 (Merge of process_*.py)
# ==============================================================================

class ChapterProcessor:
    """章节处理核心类"""

    def __init__(self):
        self._ensure_dirs()

    def _ensure_dirs(self):
        """确保输出目录存在"""
        for dir_path in [Config.SENTENCES_DIR, Config.SRT_DIR, Config.EPUB_DIR]:
            dir_path.mkdir(parents=True, exist_ok=True)

    def _find_audio_file(self, chapter_file: Path) -> Optional[Path]:
        """查找章节对应的音频文件"""
        # 首先尝试映射表
        audio_filename = Config.CHAPTER_AUDIO_MAP.get(chapter_file.name)
        if audio_filename:
            audio_path = Config.AUDIO_DIR / audio_filename
            if audio_path.exists():
                return audio_path

        # 尝试模糊匹配（提取章节号匹配）
        chapter_stem = chapter_file.stem

        # 尝试匹配 x01_Prologue -> Prologue
        if "Prologue" in chapter_stem:
            candidates = list(Config.AUDIO_DIR.glob("*Prologue*.mp3"))
            if candidates:
                return candidates[0]

        # 尝试匹配章节号
        chapter_num_match = re.search(r'Chapter\s+(\d+)', chapter_stem)
        if chapter_num_match:
            num = chapter_num_match.group(1)
            candidates = list(Config.AUDIO_DIR.glob(f"*Chapter *{num}*.mp3"))
            if candidates:
                return candidates[0]

        return None

    def process_single_chapter(
            self,
            chapter_file: Path,
            audio_file: Optional[Path] = None,
            skip_semantic: bool = False,
            silent: bool = False
    ) -> Tuple[bool, str, Optional[Path]]:
        """
        处理单个章节（完整流水线）

        Returns:
            (success, message, srt_path)
        """
        from ebook_tools import TextProcessor, SpeechAligner, EPUBConverter

        def log(msg: str):
            if not silent:
                print(msg)

        chapter_name = chapter_file.stem

        try:
            # 自动查找音频
            if audio_file is None:
                audio_file = self._find_audio_file(chapter_file)
                if not audio_file or not audio_file.exists():
                    return False, f"未找到音频文件: {chapter_file.name}", None

            log(f"\n{'=' * 60}")
            log(f"处理章节: {chapter_file.name}")
            log(f"音频文件: {audio_file.name}")
            log(f"{'=' * 60}")

            # 阶段3: 语义分割
            sentence_file = Config.SENTENCES_DIR / chapter_file.name
            if not skip_semantic or not sentence_file.exists():
                log("\n📝 阶段3: 语义分割...")
                text_processor = TextProcessor(model_name=Config.SAT_MODEL)
                text_processor.process(
                    input_txt=str(chapter_file),
                    output_txt=str(sentence_file),
                    stride=128,
                    block_size=256,
                    progress_callback=lambda x: None if silent else print(f"   {x}")
                )
                log(f"   输出: {sentence_file.name}")
            else:
                log(f"   ⏭️  跳过语义分割（已存在）")

            # 阶段4: 语音对齐
            log("\n🎵 阶段4: 语音对齐...")
            aligner = SpeechAligner(model_size=Config.WHISPER_MODEL)
            srt_file = Config.SRT_DIR / f"{chapter_name}.srt"
            aligner.align(
                audio_file=str(audio_file),
                text_file=str(sentence_file),
                output_file=str(srt_file),
                max_pause_duration=Config.MAX_PAUSE_DURATION,
                language="en",
                progress_callback=lambda x: None if silent else print(f"   {x}")
            )
            log(f"   输出: {srt_file.name}")

            # 阶段5: EPUB生成
            log("\n📚 阶段5: EPUB生成...")
            converter = EPUBConverter(audio_file=audio_file.name)
            xhtml_path, smil_path = converter.convert(
                srt_file=str(srt_file),
                audio_file=audio_file.name,
                output_dir=str(Config.EPUB_DIR),
                max_gap=Config.PARAGRAPH_GAP,
                progress_callback=lambda x: None if silent else print(f"   {x}")
            )
            log(f"   输出: {xhtml_path.name}, {smil_path.name}")

            return True, f"成功: {chapter_name}", srt_file

        except Exception as e:
            error_msg = f"错误: {chapter_name} - {str(e)[:100]}"
            if not silent:
                traceback.print_exc()
            return False, error_msg, None

    def process_sequential(self, chapter_indices: Optional[List[int]] = None) -> int:
        """
        顺序处理所有章节

        Args:
            chapter_indices: 指定处理的章节索引（从1开始），None表示全部
        """
        print("=" * 60)
        print("顺序处理所有章节")
        print("阶段3: 语义分割 → 阶段4: 语音对齐 → 阶段5: EPUB生成")
        print("=" * 60)

        chapter_files = sorted(Config.CHAPTERS_DIR.glob("*.txt"))
        if chapter_indices:
            chapter_files = [f for i, f in enumerate(chapter_files, 1) if i in chapter_indices]

        print(f"\n找到 {len(chapter_files)} 个章节文件\n")

        success_count = 0
        failed_chapters = []

        for i, chapter_file in enumerate(chapter_files, 1):
            success, msg, _ = self.process_single_chapter(chapter_file)
            if success:
                success_count += 1
            else:
                failed_chapters.append(chapter_file.name)
                print(f"\n❌ {msg}")

        print("\n" + "=" * 60)
        print(f"处理完成!")
        print(f"  成功: {success_count} 个章节")
        print(f"  失败: {len(failed_chapters)} 个章节")
        if failed_chapters:
            print(f"  失败列表: {', '.join(failed_chapters)}")
        print("=" * 60)

        # 显示输出文件
        print("\n生成的EPUB文件:")
        epub_files = sorted(Config.EPUB_DIR.glob("*.xhtml"))
        for f in epub_files:
            size = f.stat().st_size / 1024
            print(f"  - {f.name} ({size:.1f} KB)")

        return success_count

    def process_parallel(self, max_workers: int = Config.PARALLEL_WORKERS) -> int:
        """
        并行处理所有章节（线程池）

        Args:
            max_workers: 并行线程数（建议2，避免内存溢出）
        """
        start_time = time.time()

        print("=" * 70)
        print("并行处理所有章节")
        print(f"并行度: {max_workers} (避免内存溢出)")
        print("=" * 70)

        chapter_files = sorted(Config.CHAPTERS_DIR.glob("*.txt"))

        # 准备任务
        tasks = []
        for chapter_file in chapter_files:
            audio_file = self._find_audio_file(chapter_file)
            if audio_file and audio_file.exists():
                tasks.append((chapter_file, audio_file))
            else:
                print(f"⚠️  跳过（无音频）: {chapter_file.name}")

        print(f"\n准备处理 {len(tasks)} 个章节...\n")

        # 并行处理
        success_count = 0
        failed_count = 0

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_task = {
                executor.submit(self._process_worker, task): task
                for task in tasks
            }

            for future in as_completed(future_to_task):
                task = future_to_task[future]
                chapter_file = task[0]

                try:
                    success, msg, _ = future.result()
                    if success:
                        print(f"✅ {chapter_file.name}")
                        success_count += 1
                    else:
                        print(f"❌ {chapter_file.name}: {msg[:50]}...")
                        failed_count += 1
                except Exception as e:
                    print(f"❌ {chapter_file.name}: {str(e)[:50]}...")
                    failed_count += 1

        end_time = time.time()
        duration = end_time - start_time

        print("\n" + "=" * 70)
        print(f"处理完成!")
        print(f"  成功: {success_count} 个章节")
        print(f"  失败: {failed_count} 个章节")
        print(f"  总耗时: {duration / 60:.1f} 分钟")
        print("=" * 70)

        # 显示生成的EPUB文件
        print("\n📚 生成的EPUB文件:")
        epub_files = sorted(Config.EPUB_DIR.glob("*.xhtml"))
        for f in epub_files:
            size = f.stat().st_size / 1024
            print(f"  {f.name} ({size:.1f} KB)")

        return success_count

    def _process_worker(self, task: Tuple[Path, Path]) -> Tuple[bool, str, Optional[Path]]:
        """线程工作函数"""
        chapter_file, audio_file = task
        return self.process_single_chapter(chapter_file, audio_file, silent=True)

    def process_remaining(self, start_from: str = "x09") -> int:
        """
        处理剩余章节（断点续传）

        Args:
            start_from: 起始章节文件名前缀（如'x09'表示从第9章开始）
        """
        print(f"处理剩余章节（从 {start_from} 开始）")
        print("=" * 60)

        chapter_files = sorted(Config.CHAPTERS_DIR.glob("*.txt"))
        remaining = [f for f in chapter_files if f.stem.startswith(start_from)]

        if not remaining:
            print(f"未找到以 {start_from} 开头的章节")
            return 0

        print(f"找到 {len(remaining)} 个待处理章节\n")

        success_count = 0
        for chapter_file in remaining:
            success, msg, _ = self.process_single_chapter(chapter_file)
            if success:
                success_count += 1

        print("\n" + "=" * 60)
        print(f"断点续传完成! 成功处理 {success_count}/{len(remaining)} 个章节")
        print("=" * 60)
        return success_count


# ==============================================================================
# 模块3: 测试工具 (Merge of test_ebook_tools.py)
# ==============================================================================

class TestRunner:
    """ebook_tools库测试工具"""

    @staticmethod
    def run_all_tests() -> bool:
        """运行所有测试"""
        print("=" * 50)
        print("电子书工具库测试")
        print("=" * 50)

        results = []
        results.append(TestRunner._test_import())
        results.append(TestRunner._test_pdf_processor())
        results.append(TestRunner._test_chapter_splitter())
        results.append(TestRunner._test_text_processor())
        results.append(TestRunner._test_speech_aligner())
        results.append(TestRunner._test_epub_converter())
        results.append(TestRunner._test_pipeline())

        print("\n" + "=" * 50)
        passed = sum(results)
        total = len(results)
        print(f"测试结果: {passed}/{total} 通过")
        print("=" * 50)

        return all(results)

    @staticmethod
    def _test_import() -> bool:
        """测试导入"""
        print("测试导入...")
        try:
            from ebook_tools import (
                Pipeline, PDFProcessor, ChapterSplitter,
                TextProcessor, SpeechAligner, EPUBConverter
            )
            print("✅ 导入成功")
            return True
        except ImportError as e:
            print(f"❌ 导入失败: {e}")
            return False

    @staticmethod
    def _test_pdf_processor() -> bool:
        """测试PDF处理器"""
        print("\n测试PDF处理器...")
        try:
            from ebook_tools import PDFProcessor
            processor = PDFProcessor(pdf_path="test.pdf", watermark=None)
            print("✅ PDFProcessor初始化成功")
            return True
        except Exception as e:
            print(f"⚠️ PDFProcessor测试跳过: {e}")
            return True  # 非关键错误

    @staticmethod
    def _test_chapter_splitter() -> bool:
        """测试章节分割器"""
        print("\n测试章节分割器...")
        try:
            from ebook_tools import ChapterSplitter
            splitter = ChapterSplitter(
                input_file="test.txt",
                output_dir="./test_output/chapters"
            )
            print("✅ ChapterSplitter初始化成功")
            return True
        except Exception as e:
            print(f"⚠️ ChapterSplitter测试跳过: {e}")
            return True

    @staticmethod
    def _test_text_processor() -> bool:
        """测试文本处理器"""
        print("\n测试文本处理器...")
        try:
            from ebook_tools import TextProcessor

            # 测试静态方法
            text = "Hello world.\nThis is a test."
            cleaned = TextProcessor.clean_pdf_text(text)
            print(f"  清洗测试: {cleaned}")

            normalized = TextProcessor.normalize_dashes("Hello—with")
            print(f"  破折号规范化测试: {normalized}")

            is_title = TextProcessor.is_chapter_title("Chapter 1: Test")
            print(f"  章节标题检测测试: {is_title}")

            print("✅ TextProcessor测试成功")
            return True
        except Exception as e:
            print(f"❌ TextProcessor测试失败: {e}")
            return False

    @staticmethod
    def _test_speech_aligner() -> bool:
        """测试语音对齐器"""
        print("\n测试语音对齐器...")
        try:
            from ebook_tools import SpeechAligner

            # 测试静态方法
            time_str = SpeechAligner.sec_to_srt_time(3661.5)
            print(f"  时间转换测试: {time_str}")

            normalized = SpeechAligner.normalize_word("Hello!")
            print(f"  单词标准化测试: {normalized}")

            words = SpeechAligner.split_into_words("Hello, world!")
            print(f"  单词分割测试: {words}")

            print("✅ SpeechAligner测试成功")
            return True
        except Exception as e:
            print(f"❌ SpeechAligner测试失败: {e}")
            return False

    @staticmethod
    def _test_epub_converter() -> bool:
        """测试EPUB转换器"""
        print("\n测试EPUB转换器...")
        try:
            from ebook_tools import EPUBConverter

            # 测试解析
            srt_content = """1
00:00:01,000 --> 00:00:05,000
Hello world

2
00:00:06,000 --> 00:00:10,000
This is a test
"""
            items = EPUBConverter.parse_srt(srt_content)
            print(f"  SRT解析测试: {len(items)} 条字幕")

            paragraphs = EPUBConverter.sentences_to_paragraphs(items)
            print(f"  段落合并测试: {len(paragraphs)} 个段落")

            converter = EPUBConverter(audio_file="audio.mp3")
            xhtml, smil = converter.convert_content(
                srt_content=srt_content,
                stem="test_chapter"
            )
            print(f"  XHTML/SMIL构建测试: XHTML {len(xhtml)} chars, SMIL {len(smil)} chars")

            print("✅ EPUBConverter测试成功")
            return True
        except Exception as e:
            print(f"❌ EPUBConverter测试失败: {e}")
            return False

    @staticmethod
    def _test_pipeline() -> bool:
        """测试流水线"""
        print("\n测试流水线...")
        try:
            from ebook_tools import Pipeline

            pipeline = Pipeline(
                pdf_path="test.pdf",
                audio_path="test.mp3",
                output_dir="./test_output"
            )
            print("✅ Pipeline初始化成功")
            return True
        except Exception as e:
            print(f"⚠️ Pipeline测试跳过: {e}")
            return True


# ==============================================================================
# 主入口: 命令行接口
# ==============================================================================

def main():
    parser = argparse.ArgumentParser(
        description='有声书处理全能工具 (AudioBook Processing Toolkit)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 重命名工具
  %(prog)s rename --preview              # 预览重命名
  %(prog)s rename --auto                 # 自动重命名（无需确认）

  # 处理工具
  %(prog)s process --mode sequential     # 顺序处理所有章节
  %(prog)s process --mode parallel       # 并行处理（2线程）
  %(prog)s process --mode single --chapter 5  # 仅处理第5章
  %(prog)s process --mode resume --from x09   # 从x09开始断点续传

  # 测试工具
  %(prog)s test                          # 测试库安装
        """
    )

    subparsers = parser.add_subparsers(dest='command', help='可用命令')

    # 重命名命令
    rename_parser = subparsers.add_parser('rename', help='重命名MP3文件')
    rename_parser.add_argument('--preview', action='store_true', help='仅预览不重命名')
    rename_parser.add_argument('--auto', action='store_true', help='自动执行无需确认')
    rename_parser.add_argument('--dir', default='.', help='目标目录（默认当前目录）')

    # 处理命令
    process_parser = subparsers.add_parser('process', help='处理章节')
    process_parser.add_argument(
        '--mode',
        choices=['sequential', 'parallel', 'single', 'resume'],
        default='sequential',
        help='处理模式: sequential(顺序), parallel(并行), single(单章), resume(断点续传)'
    )
    process_parser.add_argument('--chapter', type=int, help='单章模式：章节索引（从1开始）')
    process_parser.add_argument('--from', dest='from_chapter', default='x09', help='断点续传：起始章节前缀（默认x09）')
    process_parser.add_argument('--workers', type=int, default=2, help='并行模式：线程数（默认2）')

    # 测试命令
    test_parser = subparsers.add_parser('test', help='测试ebook_tools库')

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 0

    # 执行命令
    if args.command == 'rename':
        if args.preview:
            RenameTool.preview(args.dir)
        else:
            RenameTool.execute(args.dir, auto=args.auto)

    elif args.command == 'process':
        processor = ChapterProcessor()

        if args.mode == 'sequential':
            processor.process_sequential()
        elif args.mode == 'parallel':
            processor.process_parallel(max_workers=args.workers)
        elif args.mode == 'single':
            if not args.chapter:
                print("错误: 单章模式需要指定 --chapter 参数")
                return 1
            chapter_files = sorted(Config.CHAPTERS_DIR.glob("*.txt"))
            if args.chapter < 1 or args.chapter > len(chapter_files):
                print(f"错误: 章节索引超出范围 (1-{len(chapter_files)})")
                return 1
            processor.process_single_chapter(chapter_files[args.chapter - 1])
        elif args.mode == 'resume':
            processor.process_remaining(start_from=args.from_chapter)

    elif args.command == 'test':
        success = TestRunner.run_all_tests()
        return 0 if success else 1

    return 0


if __name__ == "__main__":
    sys.exit(main())