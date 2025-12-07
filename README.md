# Markdown to Dataset Converter

将Markdown文档转换为用于大语言模型微调的Alpaca格式问答对数据集。

## 功能特点

- 🔍 **递归扫描**: 自动遍历目录下的所有Markdown文件
- 🤖 **LLM驱动**: 使用大模型智能生成高质量的问答对
- 📝 **信息完整**: 确保不遗漏任何技术细节和代码示例
- 🎯 **领域专注**: 针对特定技术领域生成专业的问答内容
- 📊 **多格式输出**: 支持JSON和文本两种格式
- 🚀 **异步处理**: 高效的异步文件处理和API调用
- 📋 **详细日志**: 完整的处理过程记录和错误追踪

## 安装依赖

```bash
pip install -r requirements.txt
```

## 使用方法

### 基本用法

```bash
python markdown_to_dataset.py <目录路径> <领域名称> <输出文件>
```

### 示例

```bash
# 处理LangChain文档
python markdown_to_dataset.py /path/to/langchain-docs LangChain ./output/langchain_dataset.json

# 处理FastAPI文档
python markdown_to_dataset.py ./docs/fastapi FastAPI ./dataset/fastapi.json

# 处理React文档
python markdown_to_dataset.py /home/user/react-docs React ./react_dataset.json
```

### 命令行参数

- `directory`: 包含Markdown文件的目录路径（必需）
- `domain`: 技术领域名称，如LangChain、FastAPI等（必需）
- `output`: 输出文件路径（必需）
- `--base-url`: API Base URL（可选，默认为智谱API）
- `--api-key`: API密钥（可选，已在脚本中预设）
- `--model`: 模型名称（可选，默认为glm-4.6）

## 输出格式

### JSON格式

生成的JSON文件包含完整的数据集信息：

```json
{
  "info": {
    "domain": "LangChain",
    "total_examples": 150,
    "created_at": "2024-01-15T10:30:00",
    "format": "alpaca"
  },
  "data": [
    {
      "instruction": "如何在LangChain中创建一个基本的链？",
      "input": "",
      "output": "在LangChain中创建基本链的步骤如下：\n1. 首先导入必要的模块...\n2. 创建LLM实例...\n3. 定义链模板...",
      "metadata": {
        "source_file": "/path/to/docs/quickstart.md",
        "domain": "LangChain",
        "processed_at": "2024-01-15T10:30:00"
      }
    }
  ]
}
```

### 文本格式

同时生成的文本文件格式如下：

```
Instruction: 如何在LangChain中创建一个基本的链？
Input:
Output: 在LangChain中创建基本链的步骤如下：
1. 首先导入必要的模块...
2. 创建LLM实例...
3. 定义链模板...

--------------------------------------------------

Instruction: LangChain中的Memory组件有什么作用？
Input:
Output: LangChain的Memory组件用于...
```

## Alpaca格式说明

生成的数据集遵循Alpaca格式，包含三个主要字段：

- `instruction`: 用户的问题或指令
- `input`: 额外的上下文输入（通常为空字符串）
- `output`: 模型的回答

这种格式特别适合用于指令微调（Instruction Fine-tuning）。

## 日志记录

脚本会在运行时生成详细的日志记录：

- 控制台输出：显示处理进度和关键信息
- 日志文件：`markdown_to_dataset.log`，包含完整的处理记录

## 处理统计

处理完成后会显示详细的统计信息：

- 总文件数量
- 成功处理的文件数量
- 失败的文件列表
- 生成的问答对总数

## 注意事项

1. **API限制**: 脚本在处理每个文件后会添加1秒延迟，避免触发API限制
2. **超时处理**: 单个API请求的超时时间设置为5分钟
3. **错误恢复**: 如果某个文件处理失败，会继续处理其他文件
4. **编码格式**: 支持UTF-8编码，可以处理中文内容
5. **文件路径**: 支持绝对路径和相对路径

## API配置

脚本默认使用智谱AI的API配置：

```python
base_url = "https://open.bigmodel.cn/api/coding/paas/v4"
api_key = "b40e24837debdbb4fce444906d6d5b47.m5bb5FZA2KuPWPhT"
model = "glm-4.6"
```

如需使用其他OpenAI兼容的API，可以通过命令行参数指定：

```bash
python markdown_to_dataset.py ./docs MyDomain ./output.json \
  --base-url "https://api.openai.com/v1" \
  --api-key "your-api-key" \
  --model "gpt-4"
```

## 最佳实践

1. **文档准备**: 确保Markdown文档结构清晰，包含完整的技术内容
2. **目录组织**: 将相关文档放在同一目录下，便于主题聚焦
3. **批量处理**: 对于大量文件，可以分批处理避免超时
4. **结果验证**: 生成数据集后，建议人工抽查部分问答对的质量
5. **版本管理**: 为不同版本的数据集使用不同的输出文件名

## 故障排除

### 常见问题

1. **文件读取失败**
   - 检查文件路径是否正确
   - 确认文件编码为UTF-8
   - 验证文件权限

2. **API调用失败**
   - 检查网络连接
   - 验证API密钥是否有效
   - 确认API服务是否可用

3. **JSON解析错误**
   - 查看日志文件中的详细错误信息
   - 检查API返回的内容格式

4. **内存不足**
   - 对于特别大的文档，考虑分割处理
   - 减少并发处理的文件数量

## 扩展功能

脚本设计为可扩展的架构，可以轻松添加：

- 支持其他文档格式（如txt、rst等）
- 自定义问答对生成模板
- 批量处理多个目录
- 数据集质量评估和过滤
- 导出为其他训练格式（如HF Datasets）

## 许可证

本脚本遵循项目主仓库的许可证。

## 贡献

欢迎提交Issue和Pull Request来改进这个工具！