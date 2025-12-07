# LangChain 链(Chains)详解

## 链的概念

链是LangChain的核心抽象，用于将多个组件按特定方式组合起来，完成复杂的任务。每个链都有一个输入和一个输出，并且可以包含多个步骤。

## 基础链类型

### 1. LLMChain

最基本的链，结合LLM和提示模板：

```python
from langchain.chains import LLMChain
from langchain.llms import OpenAI
from langchain.prompts import PromptTemplate

# 创建LLM
llm = OpenAI(temperature=0.7)

# 创建提示模板
prompt = PromptTemplate(
    input_variables=["product", "audience"],
    template="为{product}写一个面向{audience}的营销文案。"
)

# 创建链
chain = LLMChain(llm=llm, prompt=prompt)

# 运行
result = chain.run(product="智能手机", audience="年轻人")
print(result)
```

### 2. SimpleSequentialChain

按顺序执行多个链：

```python
from langchain.chains import SimpleSequentialChain

# 第一个链：生成故事主题
theme_prompt = PromptTemplate(
    input_variables=["topic"],
    template="为一个关于{topic}的故事生成一个有趣的主题。"
)
theme_chain = LLMChain(llm=llm, prompt=theme_prompt)

# 第二个链：基于主题写故事
story_prompt = PromptTemplate(
    input_variables=["theme"],
    template="基于主题'{theme}'写一个短故事。"
)
story_chain = LLMChain(llm=llm, prompt=story_prompt)

# 创建顺序链
overall_chain = SimpleSequentialChain(chains=[theme_chain, story_chain])

# 运行
result = overall_chain.run("人工智能")
print(result)
```

### 3. SequentialChain

更复杂的顺序链，支持多个输入输出：

```python
from langchain.chains import SequentialChain

# 链1：生成大纲
outline_prompt = PromptTemplate(
    input_variables=["topic"],
    template="为{topic}生成一个文章大纲。"
)
outline_chain = LLMChain(
    llm=llm,
    prompt=outline_prompt,
    output_key="outline"
)

# 链2：生成引言
intro_prompt = PromptTemplate(
    input_variables=["topic", "outline"],
    template="基于主题{topic}和大纲{outline}，写一个引言。"
)
intro_chain = LLMChain(
    llm=llm,
    prompt=intro_prompt,
    output_key="introduction"
)

# 链3：生成正文
body_prompt = PromptTemplate(
    input_variables=["outline", "introduction"],
    template="基于大纲{outline}和引言{introduction}，写文章正文。"
)
body_chain = LLMChain(
    llm=llm,
    prompt=body_prompt,
    output_key="body"
)

# 创建复杂顺序链
complex_chain = SequentialChain(
    chains=[outline_chain, intro_chain, body_chain],
    input_variables=["topic"],
    output_variables=["outline", "introduction", "body"]
)

# 运行
result = complex_chain("机器学习入门")
print(result)
```

## 高级链类型

### 1. TransformChain

对输入进行转换处理：

```python
from langchain.chains import TransformChain

# 定义转换函数
def clean_text(inputs: dict) -> dict:
    text = inputs["text"]
    # 清理文本
    cleaned = text.replace("\n", " ").strip()
    cleaned = " ".join(cleaned.split())  # 规范化空格
    return {"cleaned_text": cleaned}

# 创建转换链
transform_chain = TransformChain(
    input_variables=["text"],
    output_variables=["cleaned_text"],
    transform=clean_text
)

# 使用
result = transform_chain.run("这是  一个\n包含\n  多余空格的  文本  ")
print(result)
```

### 2. Router Chain

根据输入路由到不同的子链：

```python
from langchain.chains import RouterChain
from langchain.chains.llm import LLMChain
from langchain.prompts import PromptTemplate

# 定义路由提示
router_template = """
根据用户的问题，选择合适的处理链：

问题: {input}

可用的链：
- coding: 编程相关问题
- writing: 写作相关问题
- analysis: 数据分析相关问题

选择: {{"destination": "链名称"}}
"""
router_prompt = PromptTemplate(
    template=router_template,
    input_variables=["input"]
)

# 创建子链
coding_chain = LLMChain(
    llm=llm,
    prompt=PromptTemplate(
        template="回答编程问题: {input}",
        input_variables=["input"]
    ),
    name="coding"
)

writing_chain = LLMChain(
    llm=llm,
    prompt=PromptTemplate(
        template="回答写作问题: {input}",
        input_variables=["input"]
    ),
    name="writing"
)

# 创建路由链
router_chain = RouterChain(
    chains=[coding_chain, writing_chain],
    router_prompt=router_prompt
)

# 使用
result = router_chain.run("如何在Python中实现快速排序？")
```

## 自定义链

### 创建自定义链

```python
from langchain.chains.base import Chain
from typing import Dict, List

class CustomAnalysisChain(Chain):
    """自定义分析链"""

    input_keys: List[str] = ["text"]
    output_keys: List[str] = ["analysis", "summary"]

    def __init__(self, llm, **kwargs):
        super().__init__(**kwargs)
        self.llm = llm

    def _call(self, inputs: Dict[str, str]) -> Dict[str, str]:
        text = inputs["text"]

        # 执行分析
        analysis = self.analyze_text(text)
        summary = self.summarize_text(text)

        return {
            "analysis": analysis,
            "summary": summary
        }

    def analyze_text(self, text: str) -> str:
        """分析文本"""
        prompt = f"分析以下文本的主要特点和内容：\n{text}"
        return self.llm(prompt)

    def summarize_text(self, text: str) -> str:
        """总结文本"""
        prompt = f"用一句话总结以下文本：\n{text}"
        return self.llm(prompt)

# 使用自定义链
custom_chain = CustomAnalysisChain(llm=llm)
result = custom_chain.run("要分析的文本内容...")
```

## 链的组合模式

### 1. 分支模式

```python
from langchain.schema import BaseOutputParser
from typing import List

class ListOutputParser(BaseOutputParser[List[str]]):
    """解析为字符串列表"""
    def parse(self, text: str) -> List[str]:
        # 解析逻辑
        return text.strip().split("\n")

# 创建带解析器的链
chain = LLMChain(
    llm=llm,
    prompt=PromptTemplate(
        template="列出{topic}的5个关键点，每行一个：",
        input_variables=["topic"]
    ),
    output_parser=ListOutputParser()
)

result = chain.run("机器学习")
print(result)  # 返回字符串列表
```

### 2. 条件执行

```python
from langchain.chains import ConditionalBranchChain

# 定义条件函数
def is_technical_question(inputs: dict) -> bool:
    query = inputs["query"].lower()
    technical_keywords = ["编程", "代码", "算法", "数据结构"]
    return any(keyword in query for keyword in technical_keywords)

# 创建条件链
conditional_chain = ConditionalBranchChain(
    condition_function=is_technical_question,
    true_chain=coding_chain,
    false_chain=general_chain,
    input_keys=["query"],
    output_keys=["answer"]
)

result = conditional_chain.run({"query": "如何写递归函数？"})
```

## 链的优化

### 1. 缓存优化

```python
from langchain.cache import InMemoryCache
from langchain.globals import set_llm_cache

# 启用缓存
set_llm_cache(InMemoryCache())

# 链会自动使用缓存
chain = LLMChain(llm=llm, prompt=prompt)
```

### 2. 批量处理

```python
# 批量输入
inputs = [
    {"topic": "机器学习"},
    {"topic": "深度学习"},
    {"topic": "自然语言处理"}
]

# 批量运行
results = chain.apply(inputs)
```

### 3. 异步执行

```python
import asyncio

async def async_chain_execution():
    tasks = []
    for input_data in inputs:
        task = chain.arun(input_data)
        tasks.append(task)

    results = await asyncio.gather(*tasks)
    return results

# 运行异步链
results = asyncio.run(async_chain_execution())
```

## 链的监控和调试

### 1. 详细模式

```python
# 启用详细日志
chain = LLMChain(
    llm=llm,
    prompt=prompt,
    verbose=True  # 显示中间步骤
)

# 或使用回调
from langchain.callbacks import get_openai_callback

with get_openai_callback() as cb:
    result = chain.run("测试输入")
    print(f"Token使用: {cb.total_tokens}")
    print(f"花费: ${cb.total_cost}")
```

### 2. 自定义回调

```python
from langchain.callbacks.base import BaseCallbackHandler

class CustomCallbackHandler(BaseCallbackHandler):
    def on_chain_start(self, serialized, inputs, **kwargs):
        print(f"链开始执行: {serialized.get('name', 'Unknown')}")

    def on_chain_end(self, outputs, **kwargs):
        print(f"链执行完成")

    def on_chain_error(self, error, **kwargs):
        print(f"链执行错误: {error}")

# 使用自定义回调
chain = LLMChain(
    llm=llm,
    prompt=prompt,
    callbacks=[CustomCallbackHandler()]
)
```

## 最佳实践

1. **链的设计原则**
   - 单一职责：每个链只做一件事
   - 可组合：设计可重用的组件
   - 明确接口：定义清晰的输入输出

2. **性能考虑**
   - 使用缓存减少重复计算
   - 批量处理提高效率
   - 异步执行处理并发

3. **错误处理**
   - 使用try-catch处理异常
   - 实现重试机制
   - 记录详细日志

4. **测试策略**
   - 单元测试每个链组件
   - 集成测试整个链流程
   - 使用模拟数据测试

## 总结

链是LangChain的强大功能，通过组合不同的链可以构建复杂的AI应用：

- 基础链处理简单任务
- 顺序链处理多步骤流程
- 路由链实现条件分支
- 自定义链满足特殊需求

合理使用链的组合和优化技巧，可以构建出高效、可靠的AI应用系统。