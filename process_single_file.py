#!/usr/bin/env python3
"""
Single Markdown File Processor
单独处理单个Markdown文件的脚本，用于弥补批量处理中个别文件操作失败的情况
"""

import os
import json
import argparse
import logging
import asyncio
import aiofiles
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any
from markdown_to_dataset import LLMClient

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('single_file_processor.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


class SingleFileProcessor:
    """单文件处理器"""

    def __init__(self, llm_client: LLMClient):
        self.llm_client = llm_client

    async def read_file(self, file_path: str) -> str:
        """
        异步读取文件内容

        Args:
            file_path: 文件路径

        Returns:
            文件内容
        """
        try:
            async with aiofiles.open(file_path, 'r', encoding='utf-8') as f:
                return await f.read()
        except Exception as e:
            logger.error(f"读取文件失败 {file_path}: {e}")
            return ""

    async def process_file(self, file_path: str, domain: str) -> List[Dict[str, str]]:
        """
        处理单个Markdown文件

        Args:
            file_path: 文件路径
            domain: 技术领域

        Returns:
            问答对列表
        """
        logger.info(f"开始处理文件: {file_path}")
        logger.info(f"技术领域: {domain}")

        # 读取文件内容
        content = await self.read_file(file_path)
        if not content:
            logger.error(f"文件内容为空或读取失败: {file_path}")
            return []

        # 获取文件信息
        filename = Path(file_path).name
        file_size = len(content)

        logger.info(f"文件名: {filename}")
        logger.info(f"文件大小: {file_size} 字符")

        # 生成问答对
        logger.info("正在生成问答对...")
        qa_pairs = await self.llm_client.generate_qa_pairs(content, domain, filename)

        if qa_pairs:
            # 为每个问答对添加元数据
            for qa_pair in qa_pairs:
                qa_pair['metadata'] = {
                    'source_file': file_path,
                    'filename': filename,
                    'domain': domain,
                    'file_size': file_size,
                    'processed_at': datetime.now().isoformat()
                }

            logger.info(f"✅ 成功生成 {len(qa_pairs)} 个问答对")
        else:
            logger.error(f"❌ 未能生成问答对")

        return qa_pairs

    async def save_results(self, qa_pairs: List[Dict], output_file: str, domain: str, source_file: str):
        """
        保存处理结果

        Args:
            qa_pairs: 问答对列表
            output_file: 输出文件路径
            domain: 技术领域
            source_file: 源文件路径
        """
        if not qa_pairs:
            logger.error("没有问答对可以保存")
            return

        # 转换为Alpaca格式
        alpaca_data = []
        for i, qa_pair in enumerate(qa_pairs, 1):
            alpaca_data.append({
                "instruction": qa_pair['question'],
                "input": "",
                "output": qa_pair['answer'],
                "metadata": qa_pair.get('metadata', {}),
                "index": i
            })

        # 创建完整的数据集
        dataset = {
            "info": {
                "domain": domain,
                "source_file": source_file,
                "total_examples": len(alpaca_data),
                "created_at": datetime.now().isoformat(),
                "format": "alpaca",
                "processor": "single_file_processor"
            },
            "data": alpaca_data
        }

        # 保存为JSON文件
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        async with aiofiles.open(output_path, 'w', encoding='utf-8') as f:
            await f.write(json.dumps(dataset, ensure_ascii=False, indent=2))

        logger.info(f"📄 JSON数据集已保存到: {output_path}")

        # 另外保存纯文本格式（可选）
        txt_output = output_path.with_suffix('.txt')
        with open(txt_output, 'w', encoding='utf-8') as f:
            f.write(f"源文件: {source_file}\n")
            f.write(f"技术领域: {domain}\n")
            f.write(f"处理时间: {datetime.now().isoformat()}\n")
            f.write(f"问答对数量: {len(alpaca_data)}\n")
            f.write("=" * 80 + "\n\n")

            for item in alpaca_data:
                f.write(f"问题 {item['index']}: {item['instruction']}\n")
                f.write(f"输入: {item['input']}\n")
                f.write(f"答案: {item['output']}\n")
                f.write("-" * 50 + "\n\n")

        logger.info(f"📝 文本格式数据集已保存到: {txt_output}")

        # 保存调试信息
        debug_output = output_path.with_suffix('.debug.json')
        debug_info = {
            "processing_log": {
                "source_file": source_file,
                "domain": domain,
                "file_size": qa_pairs[0]['metadata']['file_size'] if qa_pairs else 0,
                "total_qa_pairs": len(qa_pairs),
                "processing_time": datetime.now().isoformat()
            },
            "qa_pairs_preview": qa_pairs[:3] if qa_pairs else []  # 只保存前3个作为预览
        }

        with open(debug_output, 'w', encoding='utf-8') as f:
            json.dump(debug_info, f, ensure_ascii=False, indent=2)

        logger.info(f"🐛 调试信息已保存到: {debug_output}")

    def print_summary(self, qa_pairs: List[Dict], source_file: str, output_file: str):
        """打印处理摘要"""
        print("\n" + "=" * 80)
        print("📊 处理完成摘要")
        print("=" * 80)
        print(f"📁 源文件: {source_file}")
        print(f"📄 输出文件: {output_file}")
        print(f"🔢 生成问答对数量: {len(qa_pairs)}")

        if qa_pairs:
            total_chars = sum(len(qa['answer']) + len(qa['question']) for qa in qa_pairs)
            print(f"📏 总字符数: {total_chars:,}")
            print(f"📝 平均答案长度: {total_chars // len(qa_pairs):,} 字符")

        print(f"⏰ 处理时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")

        if qa_pairs:
            print("\n📋 前几个问答对预览:")
            print("-" * 40)
            for i, qa in enumerate(qa_pairs[:3], 1):
                print(f"\n{i}. 问题: {qa['question'][:80]}...")
                print(f"   答案: {qa['answer'][:100]}...")

        print("\n" + "=" * 80)


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="单独处理单个Markdown文件，生成微调数据集",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  python process_single_file.py quickstart.md LangChain ./output/quickstart_dataset.json
  python process_single_file.py /path/to/file.md "MyDomain" ./result.json --verbose
        """
    )

    parser.add_argument(
        "file_path",
        help="要处理的Markdown文件路径"
    )

    parser.add_argument(
        "domain",
        help="技术领域名称（如：LangChain、FastAPI等）"
    )

    parser.add_argument(
        "output",
        help="输出文件路径（JSON格式）"
    )

    parser.add_argument(
        "--base-url",
        default="https://open.bigmodel.cn/api/coding/paas/v4",
        help="API Base URL"
    )

    parser.add_argument(
        "--api-key",
        default="b40e24837debdbb4fce444906d6d5b47.m5bb5FZA2KuPWPhT",
        help="API Key"
    )

    parser.add_argument(
        "--model",
        default="glm-4.6",
        help="模型名称"
    )

    parser.add_argument(
        "--verbose",
        action="store_true",
        help="显示详细输出"
    )

    parser.add_argument(
        "--preview-only",
        action="store_true",
        help="只预览不保存文件"
    )

    args = parser.parse_args()

    # 设置日志级别
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # 检查文件是否存在
    if not os.path.exists(args.file_path):
        logger.error(f"文件不存在: {args.file_path}")
        return 1

    if not args.file_path.endswith('.md'):
        logger.warning(f"警告: 文件扩展名不是.md，但继续处理: {args.file_path}")

    # 创建LLM客户端
    logger.info("正在初始化LLM客户端...")
    llm_client = LLMClient(
        base_url=args.base_url,
        api_key=args.api_key,
        model=args.model
    )

    # 创建处理器
    processor = SingleFileProcessor(llm_client)

    try:
        # 处理文件
        logger.info("开始处理文件...")
        qa_pairs = await processor.process_file(args.file_path, args.domain)

        if not qa_pairs:
            logger.error("❌ 文件处理失败，没有生成问答对")
            return 1

        # 保存结果（除非只预览）
        if not args.preview_only:
            logger.info("正在保存结果...")
            await processor.save_results(qa_pairs, args.output, args.domain, args.file_path)
        else:
            logger.info("预览模式，跳过保存文件")

        # 打印摘要
        processor.print_summary(qa_pairs, args.file_path, args.output)

        logger.info("✅ 处理完成！")
        return 0

    except KeyboardInterrupt:
        logger.info("用户中断处理")
        return 130
    except Exception as e:
        logger.error(f"处理过程中发生错误: {e}")
        if args.verbose:
            import traceback
            logger.error(traceback.format_exc())
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)