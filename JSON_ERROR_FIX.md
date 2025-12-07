# JSON解析错误解决方案

## 问题描述

在使用 `markdown_to_dataset.py` 时遇到以下错误：
```
JSON解析失败，尝试修复: Invalid \escape: line 29 column 365 (char 3361)
```

## 错误原因

LLM生成的JSON字符串中包含无效的转义序列，如 `\"h` 这样的序列，不符合JSON规范。

## 解决方案

### 方案1：使用简化版处理器（推荐）

我已经创建了一个简化版的处理器 `simple_processor.py`，专门解决了这个问题：

```bash
# 使用简化版处理单个文件
python simple_processor.py /path/to/problem/file.md "Domain" ./output.json

# 特点：
# - 更稳定的JSON解析逻辑
# - 简化的错误处理
# - 保留完整的代码示例
```

### 方案2：手动处理失败文件

对于已经失败的文件，可以使用以下步骤：

1. **查看日志文件**
```bash
grep "失败的文件" markdown_to_dataset.log
```

2. **使用单文件处理工具单独处理**
```bash
python process_single_file.py ./failed/file.md "Domain" ./fixed_file.json --verbose
```

3. **如果仍有问题，使用简化版**
```bash
python simple_processor.py ./failed/file.md "Domain" ./fixed_file.json
```

### 方案3：批量重试

使用重试工具批量处理所有失败文件：

```bash
python retry_failed_files.py --from-log markdown_to_dataset.log "LangChain" ./retry_output/
```

## 技术细节

### 无效转义序列

常见的无效转义序列包括：
- `\"h` - 应该是 `"` 或 `\"`
- `\a` - JSON中不支持
- `\-` - 不需要转义的连字符

### JSON修复策略

简化版处理器采用了以下策略：

1. **智能提取**：使用括号匹配提取JSON内容
2. **简单修复**：移除无效转义序列
3. **容错处理**：解析失败时提供详细错误信息

## 使用建议

### 1. 优先使用简化版

对于新处理任务，建议使用 `simple_processor.py`：

```bash
# 优点
# - 更稳定
# - 更简单
# - 错误处理更好
python simple_processor.py ./docs "LangChain" ./dataset.json
```

### 2. 分批处理

对于大量文件，可以分批处理：

```bash
# 分批处理脚本
for file in ./docs/*.md; do
    python simple_processor.py "$file" "LangChain" "./output/$(basename $file .md).json"
    sleep 2  # 避免API限制
done
```

### 3. 质量检查

处理完成后检查数据集质量：

```bash
# 检查JSON格式
python -m json.tool output.json > /dev/null && echo "JSON格式正确" || echo "JSON格式错误"

# 统计信息
python -c "
import json
data = json.load(open('output.json'))
print(f'总问答对: {len(data[\"data\"])}')
"
```

## 预防措施

### 1. 改进提示词

确保提示词明确要求：
- 正确的JSON格式
- 正确的字符串转义
- 避免特殊字符

### 2. 限制输出长度

过长的输出更容易出现格式问题：

```python
# 在API调用中限制长度
"max_tokens": 6000  # 而不是8000
```

### 3. 验证和重试

实现自动验证和重试机制：

```python
max_retries = 3
for attempt in range(max_retries):
    try:
        result = process_file(file_path)
        validate_json(result)
        break
    except JSONDecodeError:
        if attempt == max_retries - 1:
            raise
        time.sleep(1)
```

## 总结

JSON解析错误是LLM输出格式问题的常见表现。使用 `simple_processor.py` 可以有效解决这些问题，提供更稳定的数据集生成体验。

**推荐工作流程**：
1. 使用 `simple_processor.py` 处理新文件
2. 使用 `retry_failed_files.py` 处理历史失败文件
3. 验证生成的数据集质量
4. 根据需要调整处理参数