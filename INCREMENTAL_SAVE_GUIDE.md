# 增量保存功能使用指南

## 🚀 新功能介绍

我已经创建了一个支持增量保存的版本 `markdown_to_dataset_resilient.py`，解决了你提到的数据丢失问题。

## ✨ 主要特性

### 1. **增量保存**
- 每处理一个文件，立即保存其问答对
- 不再等到全部处理完成才保存数据
- 程序中断后，已处理的数据不会丢失

### 2. **状态管理**
- 记录处理进度和状态
- 支持从中断处继续处理
- 跟踪成功和失败的文件

### 3. **多文件输出**
- `processing_state.json` - 处理状态和进度
- `qa_pairs.jsonl` - 每行一个JSON格式的问答对
- `failed_files.json` - 失败文件列表
- `final_dataset_*.json` - 最终的Alpaca格式数据集

## 🔧 使用方法

### 基本用法

```bash
python markdown_to_dataset_resilient.py <目录> <领域> <输出目录>
```

### 示例

```bash
# 处理LangChain文档
python markdown_to_dataset_resilient.py ./docs LangChain ./output

# 处理大目录，支持中断后继续
python markdown_to_dataset_resilient.py ./large_docs "FastAPI" ./dataset_output --resume

# 使用自定义API配置
python markdown_to_dataset_resilient.py ./docs "React" ./react_output \
    --base-url https://api.openai.com/v1 \
    --api-key your-key \
    --model gpt-4
```

## 📁 输出文件结构

```
output_directory/
├── processing_state.json      # 处理状态
├── qa_pairs.jsonl           # 问答对（每行一个JSON）
├── failed_files.json         # 失败文件列表
├── final_dataset_*.json      # 最终数据集
└── markdown_to_dataset_resilient.log  # 详细日志
```

## 🔄 断点续传

### 场景1：程序意外中断

```bash
# 程序中断后，使用 --resume 继续
python markdown_to_dataset_resilient.py ./docs "LangChain" ./output --resume
```

### 场景2：添加新文件

```bash
# 继续处理，会跳过已处理的文件
python markdown_to_dataset_resilient.py ./docs "LangChain" ./output
```

## 📊 状态文件解析

### processing_state.json 格式

```json
{
  "domain": "LangChain",
  "started_at": "2024-01-15T10:30:00",
  "processed_files": [
    "/path/to/file1.md",
    "/path/to/file2.md"
  ],
  "failed_files": [
    {
      "file_path": "/path/to/failed.md",
      "error": "API超时",
      "timestamp": "2024-01-15T10:35:00"
    }
  ],
  "total_qa_pairs": 50,
  "current_batch": 0
}
```

## 🛠️ 故障恢复

### 查看处理进度

```bash
# 查看状态文件
cat output/processing_state.json | jq '.processed_files | length'

# 查看失败文件
cat output/failed_files.json

# 查看已处理的问答对数量
wc -l output/qa_pairs.jsonl
```

### 手动处理失败文件

```bash
# 使用单文件工具处理失败的文件
python process_single_file.py ./failed/file.md "Domain" ./manual_output.json

# 将结果添加到主数据集
cat manual_output.json >> output/qa_pairs.jsonl
```

### 合并多次运行的结果

```python
import json

# 合并多个jsonl文件
def merge_jsonl_files(pattern, output_file):
    all_qa_pairs = []
    import glob

    for file_path in glob.glob(pattern):
        with open(file_path, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    all_qa_pairs.append(json.loads(line))

    # 生成最终数据集
    dataset = {
        "info": {
            "domain": "LangChain",
            "total_examples": len(all_qa_pairs),
            "created_at": datetime.now().isoformat(),
            "format": "alpaca"
        },
        "data": all_qa_pairs
    }

    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(dataset, f, ensure_ascii=False, indent=2)
```

## 📈 性能优势

### 对比原版本

| 特性 | 原版本 | 增量保存版本 |
|------|--------|--------------|
| 数据安全 | ❌ 中断丢失 | ✅ 实时保存 |
| 进度可见 | ❌ 无法知道 | ✅ 实时显示 |
| 断点续传 | ❌ 需要重新开始 | ✅ 支持续传 |
| 内存使用 | ❌ 大量内存 | ✅ 流式处理 |
| 失败处理 | ❌ 难以定位 | ✅ 详细记录 |

### 适用场景

1. **大规模文档处理**
   - 成千上万的Markdown文件
   - 长时间运行的任务
   - 网络不稳定的场景

2. **网络不稳定**
   - API调用可能失败
   - 网络超时常见
   - 需要重试机制

3. **调试和测试**
   - 逐步处理，及时查看结果
   - 快速定位问题文件
   - 无需重新运行全部

## ⚡ 最佳实践

### 1. 监控处理进度

```bash
# 实时监控日志
tail -f markdown_to_dataset_resilient.log

# 定期检查输出文件
watch -n 5 'ls -la output/ && echo "---" && wc -l output/qa_pairs.jsonl'
```

### 2. 分批处理大任务

```bash
# 分批处理策略
python markdown_to_dataset_resilient.py ./docs/batch1 "Domain" ./output1
python markdown_to_dataset_resilient.py ./docs/batch2 "Domain" ./output2
```

### 3. 数据质量检查

```bash
# 检查生成的问答对
head -5 output/qa_pairs.jsonl | jq '.'
echo "---"
tail -5 output/qa_pairs.jsonl | jq '.'
```

## 🔍 故障排除

### 常见问题

1. **状态文件损坏**
   ```bash
   # 删除状态文件，重新开始
   rm output/processing_state.json
   ```

2. **问答对文件格式错误**
   ```bash
   # 验证jsonl格式
   python -c "
   import json
   for line in open('qa_pairs.jsonl'):
       try:
           json.loads(line)
       except:
           print(f'Invalid line: {line[:50]}...')
   "
   ```

3. **权限问题**
   ```bash
   # 确保输出目录有写权限
   chmod 755 output/
   ```

## 📋 总结

增量保存版本解决了原版本的主要痛点：

✅ **数据安全** - 实时保存，不再丢失数据
✅ **进度可见** - 实时了解处理进度
✅ **断点续传** - 支持从中断处继续
✅ **失败追踪** - 详细记录失败原因
✅ **内存高效** - 流式处理，不占用大量内存

对于大规模文档处理任务，强烈推荐使用 `markdown_to_dataset_resilient.py`！