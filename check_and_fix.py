#!/usr/bin/env python3
"""
检查和修复增量保存的问题
"""

import os
import json
import aiofiles
from pathlib import Path
from datetime import datetime

def check_status(output_dir):
    """检查输出目录的状态"""
    output_path = Path(output_dir)
    if not output_path.exists():
        print(f"❌ 输出目录不存在: {output_dir}")
        return

    files = list(output_path.glob("*"))
    print(f"📁 输出目录内容: {output_path}")
    for f in files:
        print(f"  - {f.name}")

    # 检查状态文件
    state_file = output_path / "processing_state.json"
    if state_file.exists():
        with open(state_file, 'r') as f:
            state = json.load(f)

        print(f"\n📊 处理状态:")
        print(f"  领域: {state.get('domain', 'Unknown')}")
        print(f"  已处理文件数: {len(state.get('processed_files', []))}")
        print(f"  失败文件数: {len(state.get('failed_files', []))}")
        print(f"  问答对总数: {state.get('total_qa_pairs', 0)}")

        if state.get('processed_files'):
            print(f"\n✅ 已处理的文件:")
            for i, file_path in enumerate(state['processed_files'][:5], 1):
                print(f"  {i}. {file_path}")
            if len(state['processed_files']) > 5:
                print(f"  ... 还有 {len(state['processed_files']) - 5} 个文件")
    else:
        print("\n❌ 没有状态文件")

def check_qa_pairs_file(output_dir):
    """检查qa_pairs.jsonl文件"""
    qa_pairs_file = Path(output_dir) / "qa_pairs.jsonl"
    if qa_pairs_file.exists():
        try:
            count = 0
            with open(qa_pairs_file, 'r', encoding='utf-8') as f:
                for line in f:
                    if line.strip():
                        # 验证JSON格式
                        try:
                            data = json.loads(line)
                            count += 1
                        except json.JSONDecodeError as e:
                            print(f"❌ 第 {count+1} 行JSON格式错误: {e}")
                            return False
            print(f"✅ qa_pairs.jsonl 包含 {count} 个问答对")
            return True
        except Exception as e:
            print(f"❌ 读取qa_pairs.jsonl失败: {e}")
            return False
    else:
        print("❌ qa_pairs.jsonl 文件不存在")
        return False

async def fix_state_from_qa_pairs(output_dir):
    """从qa_pairs.jsonl修复状态文件"""
    qa_pairs_file = Path(output_dir) / "qa_pairs.jsonl"
    state_file = Path(output_dir) / "processing_state.json"

    if not qa_pairs_file.exists():
        print("❌ qa_pairs.jsonl 文件不存在，无法修复")
        return

    if not state_file.exists():
        print("❌ 处理状态文件不存在，无法修复")
        return

    try:
        # 读取当前状态
        with open(state_file, 'r', encoding='utf-8') as f:
            state = json.load(f)

        # 计算实际的问答对数量
        actual_qa_pairs = 0
        async with aiofiles.open(qa_pairs_file, 'r', encoding='utf-8') as f:
            async for line in f:
                if line.strip():
                    actual_qa_pairs += 1

        # 更新状态
        state['total_qa_pairs'] = actual_qa_pairs
        state['updated_at'] = datetime.now().isoformat()

        with open(state_file, 'w', encoding='utf-8') as f:
            json.dump(state, f, ensure_ascii=False, indent=2)

        print(f"✅ 已修复状态文件")
        print(f"  原始统计: {state.get('total_qa_pairs', 0)} 个问答对")
        print(f"  实际统计: {actual_qa_pairs} 个问答对")

        return True

    except Exception as e:
        print(f"❌ 修复失败: {e}")
        return False

def main():
    import argparse

    parser = argparse.ArgumentParser(description="检查和修复增量保存问题")
    parser.add_argument("output_dir", help="输出目录路径")
    args = parser.parse_args()

    print("🔍 检查增量保存状态...")
    check_status(args.output_dir)

    print("\n📝 检查qa_pairs.jsonl文件...")
    qa_pairs_ok = check_qa_pairs_file(args.output_dir)

    if qa_pairs_ok:
        print("\n🔧 尝试修复状态文件...")
        import asyncio
        success = asyncio.run(fix_state_from_qa_pairs(args.output_dir))
        if success:
            print("✅ 修复完成！")
        else:
            print("❌ 修复失败")
    else:
        print("\n⚠️ 请检查日志文件: markdown_to_dataset_resilient.log")

if __name__ == "__main__":
    main()