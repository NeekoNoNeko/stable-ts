import fitz
import regex as re
from pathlib import Path

# -------------------- 可调整参数 --------------------
WATERMARK = "Goldenagato | mp4directs.com"  # 要剔除的水印关键字
# ---------------------------------------------------


def clean_line(line: str) -> str | None:
    """
    返回:
      - None : 丢弃该行
      - ""   : 保留为空行
      - str  : 保留内容
    """
    line = line.rstrip()

    # 空行：原样保留（上层统一处理）
    if not line.strip():
        return ""

    # 纯数字（页码）
    if re.fullmatch(r"\d+", line):
        return None

    # 水印
    if WATERMARK in line:
        return None

    # 章节 / 时间跳转分隔符（*** / --- / —— 等）
    # → 转为空行（方案 B）
    if re.fullmatch(r"[\*\-\u2014\u2013\s]{3,}", line):
        return ""

    return line


def pdf_to_txt(pdf_path: str, out_txt: str) -> None:
    """只去除页码、水印、分隔符，保留原始段落结构"""
    doc = fitz.open(pdf_path)
    buf: list[str] = []

    for page in doc:
        for b in page.get_text("dict")["blocks"]:
            if b.get("type") != 0:
                continue

            for line in b["lines"]:
                # 合并同一行的所有 spans
                raw = "".join(sp["text"] for sp in line["spans"])

                cleaned = clean_line(raw)
                if cleaned is not None:
                    buf.append(cleaned)
                    buf.append("\n")

        buf.append("\n")  # 页与页之间强制空行

    Path(out_txt).write_text("".join(buf), encoding="utf-8")
    print(f"✅ 输出完成：{out_txt}")


# -------------------- 入口 --------------------
if __name__ == "__main__":
    pdf = r"../book/Mushoku Tensei Vol. 1.pdf"
    pdf_to_txt(pdf, "../cache/book_cleaned.txt")
