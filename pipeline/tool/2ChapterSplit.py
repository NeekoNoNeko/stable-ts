import os
import re

INPUT_TXT = "../cache/book_cleaned.txt"
OUT_DIR = "../cache/chapters"

# =========================
# 1. 读取全文
# =========================
with open(INPUT_TXT, "r", encoding="utf-8") as f:
    text = f.read()

lines = text.splitlines()

# =========================
# 2. 定位目录
# =========================
toc_start = None
for i, line in enumerate(lines):
    if line.strip().lower() in {"table of contents", "contents"}:
        toc_start = i
        break

if toc_start is None:
    raise RuntimeError("未找到 Table of Contents")

toc_block = lines[toc_start: toc_start + 200]

# =========================
# 3. 提取目录章节（去重）
# =========================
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

if not chapters:
    raise RuntimeError("目录中未识别到章节")

print(f"[INFO] 目录识别到 {len(chapters)} 个章节")

# =========================
# 4. 在正文中找章节位置
# =========================
chapter_pos = []

for chap_id, chap_title in chapters:

    # ---- Prologue ----
    if chap_id == "Prologue":
        pattern = r'^\s*Prologue\s*$'
        matches = list(re.finditer(pattern, text, re.MULTILINE))

        # 取最后一个后面有正文的
        for m in reversed(matches):
            if text[m.end():].strip():
                chapter_pos.append(("Prologue", m.start()))
                break
        continue

    # ---- Chapter N ----
    if chap_id.startswith("Chapter"):
        pattern = (
            rf'^\s*{re.escape(chap_id)}\s*:?\s*\n+'
            rf'\s*{re.escape(chap_title)}\s*$'
        )

    # ---- Extra Chapter ----
    else:
        pattern = (
            r'^\s*Extra\s+Chapter\s*:?\s*\n+'
            rf'\s*{re.escape(chap_title)}\s*$'
        )

    matches = list(re.finditer(pattern, text, re.MULTILINE))
    if matches:
        title = f"{chap_id} {chap_title}"
        chapter_pos.append((title, matches[-1].start()))
    else:
        print(f"[WARN] 正文未匹配到: {chap_id} {chap_title}")

# =========================
# 5. 排序 & 切割
# =========================
chapter_pos.sort(key=lambda x: x[1])
os.makedirs(OUT_DIR, exist_ok=True)

for i, (title, start) in enumerate(chapter_pos):
    end = chapter_pos[i + 1][1] if i + 1 < len(chapter_pos) else len(text)
    content = text[start:end].strip()

    safe = re.sub(r'[\\/:*?"<>|]', '', title)
    fname = f"x{i+1:02d}_{safe}.txt"

    with open(os.path.join(OUT_DIR, fname), "w", encoding="utf-8") as f:
        f.write(content)

    print(f"[OK] 输出 {fname}")
