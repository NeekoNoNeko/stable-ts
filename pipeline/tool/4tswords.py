import stable_whisper
import re


# ========= 基础工具 =========

def normalize_word(word: str) -> str:
    """标准化单个单词：小写，只保留字母数字和撇号"""
    word = word.lower()
    word = re.sub(r"[^a-z0-9']", "", word)
    return word


def sec_to_srt_time(t):
    """将秒级时间转换为 SRT 格式时间 (hh:mm:ss,SSS)"""
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    ms = int((t - int(t)) * 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def rhythm_split(word_stream, max_pause_duration=0.3):
    """根据停顿时间将文本按节奏分行"""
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


def split_into_words(text: str) -> list[str]:
    """将文本拆分为单词列表，正确处理标点符号"""
    text = text.lower()
    text = re.sub(r"[^a-z0-9'\s]", "", text)  # 移除非单词字符
    words = [w.strip() for w in text.split() if w.strip()]
    return words


def find_subsequence(word_stream, target_words, start_idx=0):
    """
    在 word_stream 中查找 target_words 子序列
    允许 word_stream 中有额外的空字符串（被过滤的标点）
    返回 (start_idx, end_idx) 或 (None, None)
    """
    if not target_words:
        return None, None

    # 预标准化目标词
    target_normalized = [normalize_word(w) for w in target_words]
    target_normalized = [w for w in target_normalized if w]  # 过滤空字符串

    if not target_normalized:
        return None, None

    n_target = len(target_normalized)
    n_stream = len(word_stream)

    # 遍历 word_stream，跳过开头的空字符串
    i = start_idx
    while i < n_stream:
        # 尝试从位置 i 开始匹配
        stream_pos = i
        target_pos = 0
        match_start = None
        match_end = None

        while stream_pos < n_stream and target_pos < n_target:
            stream_word = normalize_word(word_stream[stream_pos]['word'])

            # 跳过 word_stream 中的空字符串（被过滤的标点等）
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
                break  # 不匹配，跳出内层循环

        i += 1

    return None, None


# ========= 加载模型 =========

model = stable_whisper.load_model("base")
audio = "../audio/Chapter 4_ Master.mp3"

# 读取文案文件
with open("../cache/sentence/x05_Chapter 4 Master.txt", "r", encoding="utf-8") as f:
    lines = [l.strip() for l in f if l.strip()]

# ========= forced alignment =========

result = model.align(audio, "\n".join(lines), language="en")

# 收集所有的单词信息
all_words = []
for seg in result.segments:
    all_words.extend(seg.words)

# 将单词信息转化为可比较的形式
word_stream = [
    {
        "word": w.word,  # 保留原始单词（含标点）
        "start": w.start,
        "end": w.end,
    }
    for w in all_words
]

print(f"总共对齐了 {len(word_stream)} 个单词")
for i, w in enumerate(word_stream[:20]):
    print(f"  {i}: '{w['word']}' ({w['start']:.2f}-{w['end']:.2f})")

# ========= 按节奏分行 =========
rhythm_lines = rhythm_split(word_stream, max_pause_duration=0.3)

print(f"\n按节奏分成 {len(rhythm_lines)} 行")

# ========= 生成 SRT 文件 =========
srt_index = 1
cursor = 0
failed_lines = []

with open("../cache/srt/x05_Chapter 4 Master.srt", "w", encoding="utf-8") as out:
    for line_idx, line in enumerate(rhythm_lines):
        target_words = split_into_words(line)

        # 使用模糊匹配查找这一行在 word_stream 中的位置
        start_idx, end_idx = find_subsequence(word_stream, target_words, cursor)

        if start_idx is None:
            print(f"[WARN] 未匹配到行 #{line_idx}: {line[:50]}...")
            print(f"       目标词: {target_words}")
            print(f"       搜索范围: {cursor} 到 {len(word_stream)}")
            # 打印接下来几个单词帮助调试
            debug_end = min(cursor + 15, len(word_stream))
            debug_words = []
            for i in range(cursor, debug_end):
                nw = normalize_word(word_stream[i]['word'])
                if nw:  # 只显示非空
                    debug_words.append(f"{nw}({i})")
            print(f"       当前位置单词: {debug_words}")
            failed_lines.append((line_idx, line, target_words))
            continue

        start_time = word_stream[start_idx]['start']
        end_time = word_stream[end_idx]['end']
        cursor = end_idx + 1

        # 输出为 SRT 格式
        out.write(f"{srt_index}\n")
        out.write(f"{sec_to_srt_time(start_time)} --> {sec_to_srt_time(end_time)}\n")
        out.write(line + "\n\n")
        srt_index += 1

print(f"\nSRT 字幕文件已生成")
print(f"成功匹配: {srt_index - 1} 行, 失败: {len(failed_lines)} 行")

if failed_lines:
    print(f"\n仍有 {len(failed_lines)} 行未匹配，建议检查原文和音频的差异")