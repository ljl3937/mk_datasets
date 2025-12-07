#!/usr/bin/env python3
"""
Simple Markdown Processor
简化的Markdown处理工具，专注于解决JSON解析问题
"""

import os
import json
import argparse
import logging
import asyncio
import aiofiles
from datetime import datetime
from pathlib import Path
import re

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 简化的LLM客户端
class SimpleLLMClient:
    def __init__(self, base_url, api_key, model):
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.model = model
        self.headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }

    async def generate_qa_pairs(self, content, domain, filename):
        prompt = f"""
请将以下{domain}领域的Markdown文档转换为JSON格式的问答对。

文档文件名：{filename}
文档内容：
{content}

请严格按照以下JSON格式返回（不要添加任何其他文字）：
{{
  "qa_pairs": [
    {{
      "question": "问题",
      "answer": "详细答案，包含代码示例（如果有）"
    }}
  ]
}}

要求：
1. 只返回JSON，不要其他文字
2. 确保JSON格式完全正确
3. 答案中可以包含markdown代码块
4. 所有字符串要正确转义
"""

        import aiohttp

        async with aiohttp.ClientSession() as session:
            try:
                async with session.post(
                    f"{self.base_url}/chat/completions",
                    headers=self.headers,
                    json={
                        "model": self.model,
                        "messages": [
                            {"role": "system", "content": "你是专业的技术文档转换专家。"},
                            {"role": "user", "content": prompt}
                        ],
                        "temperature": 0.1,
                        "max_tokens": 8000
                    },
                    timeout=300
                ) as response:
                    if response.status != 200:
                        error_text = await response.text()
                        logger.error(f"API请求失败: {response.status} - {error_text}")
                        return []

                    result = await response.json()
                    content = result['choices'][0]['message']['content']

                    # 提取JSON内容
                    qa_pairs = self.extract_and_parse_json(content)
                    return qa_pairs

            except Exception as e:
                logger.error(f"处理文件 {filename} 时出错: {e}")
                return []

    def extract_and_parse_json(self, content):
        # 尝试多种方法提取JSON
        json_content = None

        # 方法1：直接查找JSON结构
        if '{"qa_pairs"' in content:
            start = content.find('{"qa_pairs"')
            if start != -1:
                # 查找对应的结束括号
                brace_count = 0
                for i in range(start, len(content)):
                    if content[i] == '{':
                        brace_count += 1
                    elif content[i] == '}':
                        brace_count -= 1
                        if brace_count == 0:
                            json_content = content[start:i+1]
                            break

        # 方法2：如果没有找到，尝试整个内容
        if json_content is None:
            json_content = content.strip()

        if not json_content:
            logger.error("未能提取到JSON内容")
            return []

        # 尝试解析JSON
        try:
            data = json.loads(json_content)
            return data.get('qa_pairs', [])
        except json.JSONDecodeError as e:
            logger.warning(f"JSON解析失败: {e}")
            # 尝试修复
            fixed_json = self.fix_json(json_content)
            try:
                data = json.loads(fixed_json)
                return data.get('qa_pairs', [])
            except json.JSONDecodeError as e2:
                logger.error(f"JSON修复后仍失败: {e2}")
                logger.error(f"原始内容: {json_content[:200]}...")
                return []

    def fix_json(self, json_str):
        # 简单的JSON修复
        # 1. 移除无效的转义序列
        fixed = re.sub(r'\\[^"\\\/bfnrt]', '', json_str)
        # 2. 修复常见的字符串问题
        fixed = fixed.replace('\n', '\\n').replace('\r', '\\r').replace('\t', '\\t')
        return fixed


async def process_single_file(file_path, domain, output_file):
    """处理单个文件"""
    logger.info(f"处理文件: {file_path}")

    # 读取文件
    async with aiofiles.open(file_path, 'r', encoding='utf-8') as f:
        content = await f.read()

    # 创建LLM客户端
    llm_client = SimpleLLMClient(
        base_url=os.getenv("LLM_BASE_URL", "https://open.bigmodel.cn/api/coding/paas/v4"),
        api_key=os.getenv("LLM_API_KEY"),
        model=os.getenv("LLM_MODEL", "glm-4.6")
    )

    # 生成问答对
    qa_pairs = await llm_client.generate_qa_pairs(content, domain, file_path)

    if qa_pairs:
        # 转换为Alpaca格式
        alpaca_data = []
        for i, qa in enumerate(qa_pairs):
            alpaca_data.append({
                "instruction": qa['question'],
                "input": "",
                "output": qa['answer'],
                "metadata": {
                    "source_file": file_path,
                    "domain": domain,
                    "processed_at": datetime.now().isoformat()
                }
            })

        # 保存数据集
        dataset = {
            "info": {
                "domain": domain,
                "total_examples": len(alpaca_data),
                "created_at": datetime.now().isoformat(),
                "format": "alpaca"
            },
            "data": alpaca_data
        }

        # 确保输出目录存在
        Path(output_file).parent.mkdir(parents=True, exist_ok=True)

        # 保存JSON
        async with aiofiles.open(output_file, 'w', encoding='utf-8') as f:
            await f.write(json.dumps(dataset, ensure_ascii=False, indent=2))

        logger.info(f"✅ 成功处理文件，生成 {len(qa_pairs)} 个问答对")
        logger.info(f"📄 输出文件: {output_file}")

        return True
    else:
        logger.error(f"❌ 文件处理失败: {file_path}")
        return False


async def main():
    parser = argparse.ArgumentParser(description="简化的Markdown处理工具")
    parser.add_argument("file_path", help="Markdown文件路径")
    parser.add_argument("domain", help="技术领域名称")
    parser.add_argument("output", help="输出文件路径")
    parser.add_argument("--verbose", action="store_true", help="详细日志")

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    if not os.path.exists(args.file_path):
        logger.error(f"文件不存在: {args.file_path}")
        return 1

    success = await process_single_file(args.file_path, args.domain, args.output)
    return 0 if success else 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)