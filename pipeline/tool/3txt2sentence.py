# -*- coding: utf-8 -*-
"""
EPUB / PDF / OCR 英文文本
→ SaT 句级切分
→ 语义级拆行（一行一句）
→ 适合 stable-ts / forced alignment
"""

from wtpsplit_lite import SaT
import re


# =========================
# PDF / OCR 换行清洗
# =========================

def clean_pdf_text(text: str) -> str:
    """
    - 单换行 / 多换行 → 空格
    """
    text = text.replace('\r\n', '\n').replace('\r', '\n')

    # 段内软换行
    text = re.sub(r'(?<!\n)\n(?!\n)', ' ', text)

    # 多换行
    text = re.sub(r'\n{2,}', ' ', text)

    return text.strip()


# =========================
# 破折号规范化（关键修复）
# =========================

def normalize_dashes(text: str) -> str:
    """
    处理 PDF / EPUB 中常见的 dash：
    myself—with → myself — with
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
# 合并被拆分的章节标题
# =========================

def merge_split_chapter_titles(text: str) -> str:
    """
    Chapter 2:
    The Creeped-Out Maid
    →
    Chapter 2: The Creeped-Out Maid
    """
    lines = [l.strip() for l in text.splitlines()]
    merged = []
    i = 0

    while i < len(lines):
        line = lines[i]

        if re.match(r'^Chapter\s+\d+:\s*$', line, flags=re.IGNORECASE):
            if i + 1 < len(lines):
                nxt = lines[i + 1]
                if nxt and nxt[0].isupper():
                    merged.append(f"{line} {nxt}")
                    i += 2
                    continue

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


# =========================
# 保护无冒号标题
# =========================

def protect_standalone_headings(text: str) -> str:
    """
    Prologue / Epilogue 单独成行
    """
    for p in [r'\bPrologue\b', r'\bEpilogue\b']:
        text = re.sub(
            p,
            lambda m: "\n" + m.group(0) + "\n",
            text,
            flags=re.IGNORECASE
        )
    return text


# =========================
# 判断是否章节标题
# =========================

def is_chapter_title(line: str) -> bool:
    return bool(re.match(
        r'^(Prologue|Epilogue|Chapter\s+\d+:|Extra\s+Chapter:)',
        line,
        flags=re.IGNORECASE
    ))


# =========================
# 句内语义拆行（正文）
# =========================

def split_long_sentence_semantically(
    sentence: str,
    min_chars=40,
    max_chars=80
):
    """
    将长句按语义停顿拆行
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
# 主流程
# =========================

def txt_to_semantic_lines(
    input_txt: str,
    output_txt: str,
    model_name="sat-3l-sm",
    stride=128,
    block_size=256,
    min_chars=40,
    max_chars=80
):
    print("📖 读取文本...")
    with open(input_txt, "r", encoding="utf-8") as f:
        raw_text = f.read()

    print("🧹 清洗 PDF / OCR 换行...")
    text = clean_pdf_text(raw_text)

    print("— 规范化破折号（em/en dash）...")
    text = normalize_dashes(text)

    print("🔧 合并章节标题...")
    text = merge_split_chapter_titles(text)
    text = protect_standalone_headings(text)

    print("🧠 加载 SaT 模型:", model_name)
    sat = SaT(model_name)

    print("✂️ SaT 句级分割...")
    sentences = sat.split(
        text,
        treat_newline_as_space=False,
        stride=stride,
        block_size=block_size,
        weighting="hat"
    )

    print("🧩 语义级拆行（跳过标题）...")
    final_lines = []

    for s in sentences:
        s = s.strip()
        if not s:
            continue

        if is_chapter_title(s):
            final_lines.append(s)
            continue

        sub_lines = split_long_sentence_semantically(
            s,
            min_chars=min_chars,
            max_chars=max_chars
        )
        final_lines.extend(sub_lines)

    print(f"✅ 最终输出行数：{len(final_lines)}")

    print("💾 写入输出文件...")
    with open(output_txt, "w", encoding="utf-8") as f:
        for line in final_lines:
            f.write(line.strip() + "\n")

    print("🎉 完成！输出：", output_txt)


# =========================
# CLI
# =========================

if __name__ == "__main__":
    txt_to_semantic_lines(
        input_txt="../cache/chapters/x05_Chapter 4 Master.txt",
        output_txt="../cache/sentence/x05_Chapter 4 Master.txt",
        model_name="sat-3l-sm",
        stride=128,
        block_size=256,
        min_chars=40,
        max_chars=80
    )
