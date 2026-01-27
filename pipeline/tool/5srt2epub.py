#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SRT → 段落级 XHTML + 连续 SMIL（EPUB3 Media Overlay 稳定版）
"""

import re
import html
from pathlib import Path

# ========== 配置 ==========
SRT_FILE   = '../cache/srt/x05_Chapter 4 Master.srt'
AUDIO_FILE = 'Chapter 4_ Master.mp3'        # EPUB 内部 Audio 目录下的文件名
OUT_DIR    = Path('../epub')
STEM       = Path(SRT_FILE).stem
# ==========================


# ---------- SRT 解析 ----------
def parse_srt(srt_text: str):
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
            r'(\d\d):(\d\d):(\d\d),(\d\d\d)', time_line
        )
        if not m:
            continue

        sh, sm, ss, sms, eh, em, es, ems = m.groups()
        start = f'{sh}:{sm}:{ss}.{sms}'
        end   = f'{eh}:{em}:{es}.{ems}'

        items.append({
            'start': start,
            'end': end,
            'text': html.escape(text)
        })

    return items


# ---------- 句子 → 段落 ----------
def sentences_to_paragraphs(items, max_gap=1.0):
    """
    把连续句子合并为自然段
    gap > max_gap 秒就切段
    """
    paragraphs = []
    cur = None

    def to_sec(t):
        h, m, s = t.split(':')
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


# ---------- 构建 XHTML + SMIL ----------
def build_xhtml_smil(paragraphs):
    # XHTML
    xhtml_ps = []
    for i, p in enumerate(paragraphs, 1):
        text = ' '.join(p['texts'])
        xhtml_ps.append(f'<p id="p{i}">{text}</p>')

    xhtml = f'''<?xml version="1.0" encoding="utf-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml">
<head>
  <title>{STEM}</title>
</head>
<body>
{chr(10).join(xhtml_ps)}
</body>
</html>'''

    # SMIL（连续时间轴）
    smil_pars = []
    prev_end = None

    for i, p in enumerate(paragraphs, 1):
        begin = prev_end or p['start']
        end = p['end']
        prev_end = end

        smil_pars.append(f'''      <par>
        <text src="../Text/{STEM}.xhtml#p{i}"/>
        <audio src="../Audio/{AUDIO_FILE}"
               clipBegin="{begin}"
               clipEnd="{end}"/>
      </par>''')

    smil = f'''<?xml version="1.0" encoding="utf-8"?>
<smil xmlns="http://www.w3.org/ns/SMIL" version="3.0"
      xmlns:epub="http://www.idpf.org/2007/ops">
  <body>
    <seq epub:textref="../Text/{STEM}.xhtml"
         epub:type="bodymatter chapter">
{chr(10).join(smil_pars)}
    </seq>
  </body>
</smil>'''

    return xhtml, smil


# ---------- main ----------
def main():
    srt_text = Path(SRT_FILE).read_text(encoding='utf-8')
    items = parse_srt(srt_text)

    if not items:
        print('❌ 没解析到任何字幕')
        return

    paragraphs = sentences_to_paragraphs(items)

    xhtml, smil = build_xhtml_smil(paragraphs)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / f'{STEM}.xhtml').write_text(xhtml, encoding='utf-8')
    (OUT_DIR / f'{STEM}.smil').write_text(smil, encoding='utf-8')

    print(f'✅ 完成：{STEM}.xhtml / {STEM}.smil')
    print(f'段落数：{len(paragraphs)}')


if __name__ == '__main__':
    main()
