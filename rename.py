import os
import re
from pathlib import Path


def rename_mushoku_files(directory="."):
    """
    重命名无职转生有声书文件
    从复杂格式提取为简洁的章节名
    """

    # 定义文件名映射规则
    def extract_new_name(old_name):
        # 匹配模式：提取 Chapter X_ 标题 或 Extra Chapter_ 标题 或 Prologue 等
        patterns = [
            # Chapter X_ Title
            (r'Chapter\s+(\d+)_\s*(.+?)\.mp3', lambda m: f"Chapter {int(m.group(1))}_ {m.group(2).strip()}.mp3"),
            # Extra Chapter
            (r'Extra Chapter_\s*(.+?)\.mp3', lambda m: f"Extra Chapter_ {m.group(1).strip()}.mp3"),
            # Prologue
            (r'Prologue', "Prologue.mp3"),
            # Epigraph (可选，如果需要保留)
            (r'Epigraph', "Epigraph.mp3"),
            # Intro/Outro (可选，如果不需要可以注释掉)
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

    # 获取所有mp3文件
    mp3_files = [f for f in os.listdir(directory) if f.endswith('.mp3')]

    print(f"找到 {len(mp3_files)} 个MP3文件")
    print("-" * 60)

    # 存储重命名计划
    rename_plan = []

    for old_name in mp3_files:
        new_name = extract_new_name(old_name)
        if new_name:
            rename_plan.append((old_name, new_name))
            print(f"准备重命名:")
            print(f"  原文件名: {old_name}")
            print(f"  新文件名: {new_name}")
            print()
        else:
            print(f"⚠️  无法解析: {old_name}")

    # 确认执行
    if not rename_plan:
        print("没有可重命名的文件")
        return

    print("-" * 60)
    confirm = input(f"确认执行以上 {len(rename_plan)} 个文件的重命名? (yes/no): ")

    if confirm.lower() in ['yes', 'y', '是']:
        success_count = 0
        for old_name, new_name in rename_plan:
            old_path = os.path.join(directory, old_name)
            new_path = os.path.join(directory, new_name)

            # 检查目标文件是否已存在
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
    else:
        print("已取消操作")


def preview_rename(directory="."):
    """
    仅预览重命名结果，不实际执行
    """

    def extract_new_name(old_name):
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

    mp3_files = sorted([f for f in os.listdir(directory) if f.endswith('.mp3')])

    print("预览重命名结果:")
    print("=" * 80)

    for old_name in mp3_files:
        new_name = extract_new_name(old_name)
        if new_name:
            # 对齐显示
            old_display = old_name[:50] + "..." if len(old_name) > 50 else old_name
            print(f"{old_display:<55} -> {new_name}")
        else:
            print(f"{old_name:<55} -> [无法解析]")

    print("=" * 80)


if __name__ == "__main__":
    import sys

    # 检查命令行参数
    if len(sys.argv) > 1 and sys.argv[1] == "--preview":
        preview_rename()
    else:
        print("使用方式:")
        print("  python rename_script.py        # 执行重命名")
        print("  python rename_script.py --preview  # 仅预览")
        print()

        # 默认先预览
        preview_rename()
        print()

        # 询问是否执行
        choice = input("是否执行重命名? (yes/no): ")
        if choice.lower() in ['yes', 'y', '是']:
            rename_mushoku_files()