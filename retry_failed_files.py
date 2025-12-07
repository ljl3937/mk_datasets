#!/usr/bin/env python3
"""
Retry Failed Files Script
批量重试处理失败的Markdown文件
"""

import os
import json
import argparse
import logging
import asyncio
from datetime import datetime
from pathlib import Path
from process_single_file import SingleFileProcessor
from markdown_to_dataset import LLMClient

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('retry_failed_files.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


class FailedFileRetryer:
    """失败文件重试器"""

    def __init__(self, llm_client: LLMClient):
        self.llm_client = llm_client
        self.processor = SingleFileProcessor(llm_client)

    async def retry_single_file(self, file_path: str, domain: str, output_dir: str) -> bool:
        """
        重试处理单个文件

        Args:
            file_path: 文件路径
            domain: 技术领域
            output_dir: 输出目录

        Returns:
            是否成功
        """
        filename = Path(file_path).stem
        output_file = os.path.join(output_dir, f"{filename}_retry.json")

        logger.info(f"🔄 重试处理文件: {file_path}")

        try:
            # 处理文件
            qa_pairs = await self.processor.process_file(file_path, domain)

            if qa_pairs:
                # 保存结果
                await self.processor.save_results(qa_pairs, output_file, domain, file_path)
                logger.info(f"✅ 成功处理: {file_path}")
                return True
            else:
                logger.error(f"❌ 重试失败: {file_path}")
                return False

        except Exception as e:
            logger.error(f"❌ 处理出错 {file_path}: {e}")
            return False

    async def extract_failed_files(self, log_file: str) -> list:
        """
        从日志文件中提取失败的文件路径

        Args:
            log_file: 日志文件路径

        Returns:
            失败文件路径列表
        """
        failed_files = []

        try:
            with open(log_file, 'r', encoding='utf-8') as f:
                for line in f:
                    if "失败的文件:" in line:
                        # 提取文件路径
                        if "  - " in line:
                            file_path = line.split("  - ")[1].strip()
                            if file_path and os.path.exists(file_path):
                                failed_files.append(file_path)

            logger.info(f"从日志中找到 {len(failed_files)} 个失败文件")
            return failed_files

        except Exception as e:
            logger.error(f"读取日志文件失败: {e}")
            return []

    async def retry_multiple_files(self, file_paths: list, domain: str, output_dir: str):
        """
        批量重试处理文件

        Args:
            file_paths: 文件路径列表
            domain: 技术领域
            output_dir: 输出目录
        """
        # 创建输出目录
        Path(output_dir).mkdir(parents=True, exist_ok=True)

        results = {
            'total': len(file_paths),
            'success': 0,
            'failed': 0,
            'failed_files': []
        }

        logger.info(f"开始批量重试 {len(file_paths)} 个文件")

        for i, file_path in enumerate(file_paths, 1):
            logger.info(f"处理进度: {i}/{len(file_paths)}")

            success = await self.retry_single_file(file_path, domain, output_dir)

            if success:
                results['success'] += 1
            else:
                results['failed'] += 1
                results['failed_files'].append(file_path)

            # 添加延迟避免API限制
            await asyncio.sleep(1)

        # 保存重试报告
        report_file = os.path.join(output_dir, f"retry_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        self.save_retry_report(results, report_file, domain)

        self.print_retry_summary(results)

    def save_retry_report(self, results: dict, report_file: str, domain: str):
        """
        保存重试报告

        Args:
            results: 重试结果
            report_file: 报告文件路径
            domain: 技术领域
        """
        report = {
            'retry_info': {
                'domain': domain,
                'retry_time': datetime.now().isoformat(),
                'total_files': results['total'],
                'success_count': results['success'],
                'failed_count': results['failed'],
                'success_rate': f"{(results['success'] / results['total'] * 100):.1f}%" if results['total'] > 0 else "0%"
            },
            'successful_files': results['total'] - len(results['failed_files']),
            'still_failed_files': results['failed_files']
        }

        with open(report_file, 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

        logger.info(f"📄 重试报告已保存到: {report_file}")

    def print_retry_summary(self, results: dict):
        """打印重试摘要"""
        print("\n" + "=" * 80)
        print("🔄 批量重试完成摘要")
        print("=" * 80)
        print(f"📊 总文件数: {results['total']}")
        print(f"✅ 成功处理: {results['success']}")
        print(f"❌ 仍然失败: {results['failed']}")

        if results['total'] > 0:
            success_rate = (results['success'] / results['total'] * 100)
            print(f"📈 成功率: {success_rate:.1f}%")

        if results['failed_files']:
            print(f"\n⚠️  仍需手动处理的文件:")
            for file_path in results['failed_files']:
                print(f"  - {file_path}")

        print("\n" + "=" * 80)


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="批量重试处理失败的Markdown文件",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 从日志文件提取失败文件并重试
  python retry_failed_files.py --from-log markdown_to_dataset.md "LangChain" ./retry_output/

  # 手动指定失败的文件列表
  python retry_failed_files.py --files file1.md file2.md file3.md "Domain" ./output/

  # 重试特定目录下的所有文件
  python retry_failed_files.py --directory ./docs "FastAPI" ./retry_output/
        """
    )

    # 输入来源选项
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument(
        "--from-log",
        help="从日志文件中提取失败文件路径"
    )
    input_group.add_argument(
        "--files",
        nargs="+",
        help="手动指定失败的文件路径列表"
    )
    input_group.add_argument(
        "--directory",
        help="重试处理整个目录下的所有文件"
    )

    parser.add_argument(
        "domain",
        help="技术领域名称（如：LangChain、FastAPI等）"
    )

    parser.add_argument(
        "output_dir",
        help="输出目录路径"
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

    args = parser.parse_args()

    # 设置日志级别
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # 创建LLM客户端
    logger.info("正在初始化LLM客户端...")
    llm_client = LLMClient(
        base_url=args.base_url,
        api_key=args.api_key,
        model=args.model
    )

    # 创建重试器
    retryer = FailedFileRetryer(llm_client)

    try:
        # 获取需要重试的文件列表
        if args.from_log:
            if not os.path.exists(args.from_log):
                logger.error(f"日志文件不存在: {args.from_log}")
                return 1

            logger.info(f"从日志文件提取失败文件: {args.from_log}")
            file_paths = await retryer.extract_failed_files(args.from_log)

        elif args.files:
            file_paths = [f for f in args.files if os.path.exists(f)]
            logger.info(f"手动指定 {len(file_paths)} 个文件进行重试")

        elif args.directory:
            if not os.path.exists(args.directory):
                logger.error(f"目录不存在: {args.directory}")
                return 1

            # 查找目录下的所有markdown文件
            directory_path = Path(args.directory)
            file_paths = [str(f) for f in directory_path.rglob("*.md")]
            logger.info(f"目录 {args.directory} 中找到 {len(file_paths)} 个Markdown文件")

        if not file_paths:
            logger.error("没有找到需要处理的文件")
            return 1

        # 批量重试处理
        await retryer.retry_multiple_files(file_paths, args.domain, args.output_dir)

        logger.info("✅ 批量重试完成！")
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