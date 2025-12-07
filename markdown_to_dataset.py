#!/usr/bin/env python3
"""
Markdown to Dataset Converter - Fixed Version
将Markdown文件转换为用于微调的Alpaca格式问答对数据集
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
        logging.FileHandler('markdown_to_dataset.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)


class LLMClient:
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
这些问答对将用于微调大语言模型，使其成为{domain}领域的专家。

要求：
1. 确保不遗漏任何重要信息
2. 问答对要覆盖文档中的所有技术概念、代码示例、配置步骤等
3. 问题要自然流畅，符合实际技术问答场景
4. 答案要准确完整，包含必要的细节和上下文
5. 代码示例要完整包含在答案中
6. 每个问答对都要有明确的针对性

文档文件名：{filename}
文档内容：
```
{content}
```

请严格按照以下要求返回JSON格式的问答对：
1. 只返回JSON数据，不要任何其他文字
2. 确保JSON格式完全正确，所有字符串正确转义
3. 代码示例保持完整的markdown格式
4. 每个问答对都要包含详细的信息

返回格式：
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
                        "max_tokens": 8000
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
                            logger.error(f"原始内容: {content}")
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
                        logger.error(f"原始内容: {content}")
                        return []

            except asyncio.TimeoutError:
                logger.error(f"处理文件 {filename} 时超时")
                return []
            except Exception as e:
                logger.error(f"处理文件 {filename} 时出错: {e}")
                return []


class MarkdownDatasetConverter:
    """Markdown数据集转换器"""

    def __init__(self, llm_client: LLMClient):
        self.llm_client = llm_client
        self.stats = {
            'total_files': 0,
            'processed_files': 0,
            'total_qa_pairs': 0,
            'failed_files': []
        }

    def find_markdown_files(self, directory: str) -> List[str]:
        """
        递归查找目录下的所有Markdown文件

        Args:
            directory: 目录路径

        Returns:
            Markdown文件路径列表
        """
        markdown_files = []
        directory_path = Path(directory)

        if not directory_path.exists():
            logger.error(f"目录不存在: {directory}")
            return []

        if not directory_path.is_dir():
            logger.error(f"路径不是目录: {directory}")
            return []

        # 递归查找所有.md文件
        for file_path in directory_path.rglob("*.md"):
            markdown_files.append(str(file_path))

        logger.info(f"找到 {len(markdown_files)} 个Markdown文件")
        return markdown_files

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
        logger.info(f"正在处理文件: {file_path}")

        # 读取文件内容
        content = await self.read_file(file_path)
        if not content:
            logger.warning(f"文件内容为空或读取失败: {file_path}")
            return []

        # 获取文件名
        filename = Path(file_path).name

        # 生成问答对
        qa_pairs = await self.llm_client.generate_qa_pairs(content, domain, filename)

        if qa_pairs:
            # 为每个问答对添加元数据
            for qa_pair in qa_pairs:
                qa_pair['metadata'] = {
                    'source_file': file_path,
                    'domain': domain,
                    'processed_at': datetime.now().isoformat()
                }

            logger.info(f"文件 {file_path} 生成了 {len(qa_pairs)} 个问答对")
        else:
            logger.warning(f"文件 {file_path} 未能生成问答对")
            self.stats['failed_files'].append(file_path)

        return qa_pairs

    async def convert_directory(self, directory: str, domain: str, output_file: str):
        """
        转换目录下的所有Markdown文件

        Args:
            directory: 输入目录
            domain: 技术领域
            output_file: 输出文件路径
        """
        # 查找所有Markdown文件
        markdown_files = self.find_markdown_files(directory)
        self.stats['total_files'] = len(markdown_files)

        if not markdown_files:
            logger.warning("没有找到Markdown文件")
            return

        all_qa_pairs = []

        # 处理每个文件
        for file_path in markdown_files:
            try:
                qa_pairs = await self.process_file(file_path, domain)
                all_qa_pairs.extend(qa_pairs)
                self.stats['processed_files'] += 1

                # 添加延迟避免API限制
                await asyncio.sleep(1)

            except Exception as e:
                logger.error(f"处理文件失败 {file_path}: {e}")
                self.stats['failed_files'].append(file_path)

        self.stats['total_qa_pairs'] = len(all_qa_pairs)

        # 保存结果
        await self.save_dataset(all_qa_pairs, output_file, domain)

        # 打印统计信息
        self.print_stats()

    async def save_dataset(self, qa_pairs: List[Dict], output_file: str, domain: str):
        """
        保存数据集

        Args:
            qa_pairs: 问答对列表
            output_file: 输出文件路径
            domain: 技术领域
        """
        # 转换为Alpaca格式
        alpaca_data = []
        for i, qa_pair in enumerate(qa_pairs):
            alpaca_data.append({
                "instruction": qa_pair['question'],
                "input": "",
                "output": qa_pair['answer'],
                "metadata": qa_pair.get('metadata', {})
            })

        # 创建完整的数据集
        dataset = {
            "info": {
                "domain": domain,
                "total_examples": len(alpaca_data),
                "created_at": datetime.now().isoformat(),
                "format": "alpaca"
            },
            "data": alpaca_data
        }

        # 保存为JSON文件
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        async with aiofiles.open(output_path, 'w', encoding='utf-8') as f:
            await f.write(json.dumps(dataset, ensure_ascii=False, indent=2))

        logger.info(f"数据集已保存到: {output_path}")

        # 另外保存纯文本格式（可选）
        txt_output = output_path.with_suffix('.txt')
        with open(txt_output, 'w', encoding='utf-8') as f:
            for item in alpaca_data:
                f.write(f"Instruction: {item['instruction']}\n")
                f.write(f"Input: {item['input']}\n")
                f.write(f"Output: {item['output']}\n")
                f.write("-" * 50 + "\n\n")

        logger.info(f"文本格式数据集已保存到: {txt_output}")

    def print_stats(self):
        """打印处理统计信息"""
        logger.info("="*50)
        logger.info("处理完成！统计信息：")
        logger.info(f"总文件数: {self.stats['total_files']}")
        logger.info(f"成功处理: {self.stats['processed_files']}")
        logger.info(f"失败文件数: {len(self.stats['failed_files'])}")
        logger.info(f"生成问答对总数: {self.stats['total_qa_pairs']}")

        if self.stats['failed_files']:
            logger.warning("失败的文件:")
            for file_path in self.stats['failed_files']:
                logger.warning(f"  - {file_path}")

        logger.info("="*50)


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description="将Markdown文件转换为微调数据集",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python markdown_to_dataset_fixed.py /path/to/docs LangChain output.json
  python markdown_to_dataset_fixed.py ./docs FastAPI ./fastapi_dataset.json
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
        "output",
        help="输出文件路径（JSON格式）"
    )

    parser.add_argument(
        "--base-url",
        default="https://open.bigmodel.cn/api/coding/paas/v4",
        help="API Base URL (默认: https://open.bigmodel.cn/api/coding/paas/v4)"
    )

    parser.add_argument(
        "--api-key",
        default="b40e24837debdbb4fce444906d6d5b47.m5bb5FZA2KuPWPhT",
        help="API Key"
    )

    parser.add_argument(
        "--model",
        default="glm-4.6",
        help="模型名称 (默认: glm-4.6)"
    )

    args = parser.parse_args()

    # 创建LLM客户端
    llm_client = LLMClient(
        base_url=args.base_url,
        api_key=args.api_key,
        model=args.model
    )

    # 创建转换器
    converter = MarkdownDatasetConverter(llm_client)

    # 开始转换
    logger.info(f"开始转换目录: {args.directory}")
    logger.info(f"技术领域: {args.domain}")
    logger.info(f"输出文件: {args.output}")

    await converter.convert_directory(args.directory, args.domain, args.output)


if __name__ == "__main__":
    asyncio.run(main())