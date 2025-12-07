#!/usr/bin/env python3
"""
Markdown to Dataset Converter - Resilient Version
支持增量保存的Markdown文件转换为微调数据集工具
"""

import os
import json
import argparse
import logging
import asyncio
import aiofiles
import aiohttp
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any
import re

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('markdown_to_dataset_resilient.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


class ResilientLLMClient:
    """OpenAI兼容的LLM客户端"""

    def __init__(self, base_url: str, api_key: str, model: str):
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.model = model
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }

    def _extract_json_content(self, content: str) -> str:
        """从响应内容中提取JSON"""
        # 方法1: 查找JSON代码块
        json_match = re.search(r'```json\s*(.*?)\s*```', content, re.DOTALL)
        if json_match:
            return json_match.group(1).strip()

        # 方法2: 查找花括号包围的内容
        brace_start = content.find('{')
        brace_end = content.rfind('}')

        if brace_start != -1 and brace_end != -1 and brace_end > brace_start:
            return content[brace_start:brace_end+1].strip()

        # 方法3: 查找包含qa_pairs的部分
        qa_pairs_match = re.search(r'"qa_pairs"\s*:\s*\[.*?\]', content, re.DOTALL)
        if qa_pairs_match:
            return f'{{"qa_pairs": {qa_pairs_match.group()}}}'

        return ""

    def _fix_json_content(self, json_content: str) -> str:
        """修复JSON内容中的常见问题"""
        import re

        # 移除可能的BOM
        json_content = json_content.replace('\ufeff', '')

        # 先尝试简单的验证
        try:
            json.loads(json_content)
            return json_content.strip()
        except json.JSONDecodeError as e:
            logger.warning(f"JSON解析失败，尝试修复: {e}")

            # 针对无效转义序列的快速修复
            if "Invalid \\escape" in str(e):
                # 移除无效的转义序列
                fixed = re.sub(r'\\[^"\\\/bfnrt]', '', json_content)
                try:
                    json.loads(fixed)
                    return fixed.strip()
                except json.JSONDecodeError:
                    pass

            # 如果还是失败，返回原始内容
            return json_content.strip()

    async def generate_qa_pairs(self, content: str, domain: str, filename: str) -> List[Dict[str, str]]:
        """
        使用LLM将Markdown内容转换为问答对

        Args:
            content: Markdown内容
            domain: 技术领域名称
            filename: 文件名（用于上下文）

        Returns:
            问答对列表
        """
        prompt = f"""
你是一个专业的技术文档专家，请将以下{domain}领域的Markdown文档内容转换为高质量的问答对。

要求：
1. 确保不遗漏任何重要信息
2. 问答对要覆盖文档中的所有技术概念、代码示例、配置步骤等
3. 问题要自然流畅，符合实际技术问答场景
4. 答案要准确完整，包含必要的细节和上下文
5. 代码示例要完整包含在答案中
6. 每个问答对都要有明确的针对性

文档文件名：{filename}

请严格按照以下JSON格式返回（不要添加任何其他文字）：
{{
  "qa_pairs": [
    {{
      "question": "具体的问题",
      "answer": "详细的答案，包含自然语言说明和代码示例（如果有的话）"
    }}
  ]
}}

特别注意：
- 确保所有字符串中的引号都正确转义
- 不要使用markdown代码块包裹整个JSON
- 代码示例保持在答案字符串中
- 确保JSON语法100%正确
"""

        async with aiohttp.ClientSession() as session:
            try:
                async with session.post(
                    f"{self.base_url}/chat/completions",
                    headers=self.headers,
                    json={
                        "model": self.model,
                        "messages": [
                            {"role": "system", "content": "你是一个专业的技术文档专家，擅长将技术文档转换为高质量的问答对。"},
                            {"role": "user", "content": prompt}
                        ],
                        "temperature": 0.1,
                        "max_tokens": 6000  # 减少token数量，降低出错概率
                    },
                    timeout=300  # 5分钟超时
                ) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        logger.error(f"API请求失败: {response.status} - {error_text}")
                        return []

                    result = await response.json()
                    content = result['choices'][0]['message']['content']

                    # 提取并解析JSON
                    try:
                        # 尝试多种方法提取JSON内容
                        json_content = self._extract_json_content(content)

                        if not json_content:
                            logger.error("未能从响应中提取JSON内容")
                            return []

                        # 尝试解析JSON
                        try:
                            data = json.loads(json_content)
                            qa_pairs = data.get('qa_pairs', [])
                            logger.info(f"成功解析出 {len(qa_pairs)} 个问答对")
                            return qa_pairs
                        except json.JSONDecodeError as e:
                            logger.warning(f"JSON解析失败，尝试修复: {e}")
                            # 尝试修复JSON内容
                            fixed_content = self._fix_json_content(json_content)
                            data = json.loads(fixed_content)
                            qa_pairs = data.get('qa_pairs', [])
                            logger.info(f"修复后成功解析出 {len(qa_pairs)} 个问答对")
                            return qa_pairs

                    except Exception as e:
                        logger.error(f"处理响应时出错: {e}")
                        return []

            except asyncio.TimeoutError:
                logger.error(f"处理文件 {filename} 时超时")
                return []
            except Exception as e:
                logger.error(f"处理文件 {filename} 时出错: {e}")
                return []


class ResilientDatasetConverter:
    """支持增量保存的Markdown数据集转换器"""

    def __init__(self, llm_client: ResilientLLMClient, output_dir: str):
        self.llm_client = llm_client
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # 状态文件
        self.state_file = self.output_dir / "processing_state.json"
        self.qa_pairs_file = self.output_dir / "qa_pairs.jsonl"  # 每行一个JSON对象
        self.failed_file = self.output_dir / "failed_files.json"

        # 加载或初始化状态
        self.state = self.load_state()

    def load_state(self) -> Dict:
        """加载处理状态"""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception as e:
                logger.error(f"加载状态文件失败: {e}")

        # 默认状态
        return {
            'domain': '',
            'started_at': datetime.now().isoformat(),
            'processed_files': [],
            'failed_files': [],
            'total_qa_pairs': 0,
            'current_batch': 0
        }

    def save_state(self):
        """保存处理状态"""
        try:
            with open(self.state_file, 'w', encoding='utf-8') as f:
                json.dump(self.state, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"保存状态文件失败: {e}")

    async def append_qa_pairs(self, qa_pairs: List[Dict], file_path: str):
        """追加问答对到文件"""
        if not qa_pairs:
            return

        try:
            # 追加到qa_pairs.jsonl文件
            async with aiofiles.open(self.qa_pairs_file, 'a', encoding='utf-8') as f:
                for qa_pair in qa_pairs:
                    # 添加元数据
                    qa_pair_with_meta = {
                        "instruction": qa_pair['question'],
                        "input": "",
                        "output": qa_pair['answer'],
                        "metadata": {
                            "source_file": file_path,
                            "domain": self.state['domain'],
                            "processed_at": datetime.now().isoformat()
                        }
                    }
                    await f.write(json.dumps(qa_pair_with_meta, ensure_ascii=False) + '\n')

            self.state['total_qa_pairs'] += len(qa_pairs)
            logger.info(f"已保存 {len(qa_pairs)} 个问答对到 {self.qa_pairs_file}")

        except Exception as e:
            logger.error(f"保存问答对失败: {e}")

    def record_failed_file(self, file_path: str, error_msg: str):
        """记录失败的文件"""
        failed_info = {
            "file_path": file_path,
            "error": error_msg,
            "timestamp": datetime.now().isoformat()
        }

        try:
            # 追加到失败文件列表
            if self.failed_file.exists():
                with open(self.failed_file, 'r', encoding='utf-8') as f:
                    failed_files = json.load(f)
            else:
                failed_files = []

            failed_files.append(failed_info)
            self.state['failed_files'] = failed_files

            # 保存失败文件列表
            with open(self.failed_file, 'w', encoding='utf-8') as f:
                json.dump(failed_files, f, ensure_ascii=False, indent=2)

            logger.warning(f"记录失败文件: {file_path}")

        except Exception as e:
            logger.error(f"记录失败文件失败: {e}")

    def find_markdown_files(self, directory: str) -> List[str]:
        """递归查找目录下的所有Markdown文件"""
        markdown_files = []
        directory_path = Path(directory)

        if not directory_path.exists():
            logger.error(f"目录不存在: {directory}")
            return []

        if not directory_path.is_dir():
            logger.error(f"路径不是目录: {directory}")
            return []

        for file_path in directory_path.rglob("*.md"):
            markdown_files.append(str(file_path))

        logger.info(f"找到 {len(markdown_files)} 个Markdown文件")
        return markdown_files

    async def read_file(self, file_path: str) -> str:
        """异步读取文件内容"""
        try:
            async with aiofiles.open(file_path, 'r', encoding='utf-8') as f:
                return await f.read()
        except Exception as e:
            logger.error(f"读取文件失败 {file_path}: {e}")
            return ""

    async def process_file(self, file_path: str) -> bool:
        """处理单个Markdown文件"""
        if file_path in self.state['processed_files']:
            logger.info(f"文件已处理过，跳过: {file_path}")
            return True

        logger.info(f"处理文件: {file_path}")

        # 读取文件内容
        content = await self.read_file(file_path)
        if not content:
            error_msg = "文件内容为空或读取失败"
            self.record_failed_file(file_path, error_msg)
            return False

        # 生成问答对
        try:
            qa_pairs = await self.llm_client.generate_qa_pairs(
                content, self.state['domain'], file_path
            )

            if qa_pairs:
                # 立即保存问答对
                await self.append_qa_pairs(qa_pairs, file_path)
                self.state['processed_files'].append(file_path)
                self.save_state()  # 保存状态
                logger.info(f"✅ 成功处理: {file_path}")
                return True
            else:
                error_msg = "未能生成问答对"
                self.record_failed_file(file_path, error_msg)
                return False

        except Exception as e:
            error_msg = f"处理异常: {str(e)}"
            self.record_failed_file(file_path, error_msg)
            return False

    async def convert_directory(self, directory: str, domain: str):
        """转换目录下的所有Markdown文件"""
        self.state['domain'] = domain
        self.save_state()

        # 查找所有Markdown文件
        markdown_files = self.find_markdown_files(directory)
        total_files = len(markdown_files)

        if not markdown_files:
            logger.warning("没有找到Markdown文件")
            return

        logger.info(f"开始处理 {total_files} 个文件")
        logger.info(f"输出目录: {self.output_dir}")

        # 处理每个文件
        for i, file_path in enumerate(markdown_files, 1):
            logger.info(f"进度: {i}/{total_files}")

            success = await self.process_file(file_path)

            # 添加延迟避免API限制
            await asyncio.sleep(1)

        # 生成最终的数据集文件
        await self.generate_final_dataset()

        # 打印最终统计
        self.print_final_stats()

    async def generate_final_dataset(self):
        """生成最终的Alpaca格式数据集"""
        if not self.qa_pairs_file.exists():
            logger.warning("没有问答对数据文件，跳过生成数据集")
            return

        logger.info("生成最终数据集...")

        # 读取所有问答对
        qa_pairs = []
        try:
            async with aiofiles.open(self.qa_pairs_file, 'r', encoding='utf-8') as f:
                async for line in f:
                    if line.strip():
                        qa_pairs.append(json.loads(line))
        except Exception as e:
            logger.error(f"读取问答对文件失败: {e}")
            return

        if not qa_pairs:
            logger.warning("没有找到有效的问答对数据")
            return

        # 创建Alpaca格式数据集
        dataset = {
            "info": {
                "domain": self.state['domain'],
                "total_examples": len(qa_pairs),
                "created_at": datetime.now().isoformat(),
                "format": "alpaca",
                "processor": "resilient_converter"
            },
            "data": qa_pairs
        }

        # 保存JSON数据集
        json_output = self.output_dir / f"final_dataset_{self.state['domain']}.json"
        try:
            with open(json_output, 'w', encoding='utf-8') as f:
                json.dump(dataset, f, ensure_ascii=False, indent=2)
            logger.info(f"✅ 最终数据集已保存: {json_output}")
        except Exception as e:
            logger.error(f"保存最终数据集失败: {e}")

    def print_final_stats(self):
        """打印最终统计信息"""
        logger.info("=" * 60)
        logger.info("🎉 处理完成！")
        logger.info("=" * 60)
        logger.info(f"📊 最终统计:")
        logger.info(f"   领域: {self.state['domain']}")
        logger.info(f"   成功处理: {len(self.state['processed_files'])} 个文件")
        logger.info(f"   失败文件: {len(self.state['failed_files'])} 个文件")
        logger.info(f"   总问答对: {self.state['total_qa_pairs']} 个")
        logger.info(f"   输出目录: {self.output_dir}")
        logger.info("=" * 60)

        if self.state['failed_files']:
            logger.warning("⚠️ 失败的文件:")
            for failed in self.state['failed_files'][-10:]:  # 只显示最后10个
                logger.warning(f"   - {failed['file_path']}: {failed['error']}")
            if len(self.state['failed_files']) > 10:
                logger.warning(f"   ... 还有 {len(self.state['failed_files']) - 10} 个失败文件")


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="将Markdown文件转换为微调数据集（支持增量保存）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python markdown_to_dataset_resilient.py /path/to/docs LangChain ./output
  python markdown_to_dataset_resilient.py ./docs FastAPI ./dataset_output --base-url https://api.openai.com/v1
        """
    )

    parser.add_argument(
        "directory",
        help="包含Markdown文件的目录路径"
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
        "--resume",
        action="store_true",
        help="从上次中断的地方继续处理"
    )

    args = parser.parse_args()

    # 创建LLM客户端
    llm_client = ResilientLLMClient(
        base_url=args.base_url,
        api_key=args.api_key,
        model=args.model
    )

    # 创建转换器
    converter = ResilientDatasetConverter(llm_client, args.output_dir)

    if args.resume:
        logger.info("🔄 从上次中断处继续处理")

    # 开始转换
    logger.info(f"🚀 开始转换目录: {args.directory}")
    logger.info(f"📚 技术领域: {args.domain}")

    await converter.convert_directory(args.directory, args.domain)


if __name__ == "__main__":
    asyncio.run(main())