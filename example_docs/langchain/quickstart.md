# LangChain 快速入门指南

## 简介

LangChain是一个强大的框架，用于构建基于大语言模型(LLM)的应用程序。它提供了一套工具和组件，帮助开发者快速构建复杂的AI应用。

## 核心组件

### 1. LLM封装器

LangChain提供了多种LLM的统一接口：

```python
from langchain.llms import OpenAI
from langchain.chat_models import ChatOpenAI

# 创建LLM实例
llm = OpenAI(model_name="text-davinci-003", temperature=0.7)
chat_model = ChatOpenAI(model="gpt-3.5-turbo")

# 调用LLM
response = llm("你好，请介绍一下LangChain")
print(response)
```

### 2. 链(Chains)

链是LangChain的核心概念，用于组合多个组件：

```python
from langchain.prompts import PromptTemplate
from langchain.chains import LLMChain

# 创建提示模板
prompt = PromptTemplate(
    input_variables=["product"],
    template="为{product}写一个简短的广告语。"
)

# 创建链
chain = LLMChain(llm=llm, prompt=prompt)

# 运行链
result = chain.run("智能手表")
print(result)
```

### 3. 记忆(Memory)

记忆组件允许模型记住之前的对话：

```python
from langchain.memory import ConversationBufferMemory
from langchain.chains import ConversationChain

# 创建记忆
memory = ConversationBufferMemory()

# 创建对话链
conversation = ConversationChain(
    llm=llm,
    memory=memory,
    verbose=True
)

# 进行对话
response1 = conversation.predict(input="我叫小明")
response2 = conversation.predict(input="你还记得我的名字吗？")
```

## 实际应用示例

### 文档问答系统

```python
from langchain.document_loaders import TextLoader
from langchain.text_splitter import CharacterTextSplitter
from langchain.embeddings import OpenAIEmbeddings
from langchain.vectorstores import Chroma
from langchain.chains import RetrievalQA

# 加载文档
loader = TextLoader("document.txt")
documents = loader.load()

# 分割文本
text_splitter = CharacterTextSplitter(chunk_size=1000, chunk_overlap=0)
texts = text_splitter.split_documents(documents)

# 创建向量数据库
embeddings = OpenAIEmbeddings()
db = Chroma.from_documents(texts, embeddings)

# 创建问答链
qa_chain = RetrievalQA.from_chain_type(
    llm=llm,
    chain_type="stuff",
    retriever=db.as_retriever()
)

# 提问
query = "这个文档的主要内容是什么？"
answer = qa_chain.run(query)
print(answer)
```

### 自定义工具代理

```python
from langchain.agents import Tool, AgentExecutor, create_react_agent
from langchain import hub

# 定义自定义工具
def search_function(query: str) -> str:
    # 实际的搜索逻辑
    return f"搜索结果: {query}"

tools = [
    Tool(
        name="Search",
        func=search_function,
        description="用于搜索信息的工具"
    )
]

# 获取提示模板
prompt = hub.pull("hwchase17/react-chat")

# 创建代理
agent = create_react_agent(llm, tools, prompt)
agent_executor = AgentExecutor(agent=agent, tools=tools, verbose=True)

# 运行代理
result = agent_executor.invoke({"input": "搜索关于LangChain的信息"})
```

## 最佳实践

### 1. 提示工程

设计好的提示模板至关重要：

```python
from langchain.prompts import PromptTemplate

# 详细的提示模板
template = """
作为一个专业的技术助手，请根据以下信息回答问题：

上下文: {context}
问题: {question}

请提供详细、准确的回答。如果信息不足，请说明需要更多信息。
"""

prompt = PromptTemplate(
    template=template,
    input_variables=["context", "question"]
)
```

### 2. 错误处理

```python
import logging
from langchain.error import LangChainError

# 配置日志
logging.basicConfig(level=logging.INFO)

try:
    result = chain.run(input_data)
except LangChainError as e:
    logging.error(f"LangChain错误: {e}")
    # 处理错误
except Exception as e:
    logging.error(f"未知错误: {e}")
```

### 3. 性能优化

```python
# 使用缓存
from langchain.cache import InMemoryCache
from langchain.globals import set_llm_cache

set_llm_cache(InMemoryCache())

# 批量处理
inputs = ["问题1", "问题2", "问题3"]
results = chain.batch(inputs)

# 异步处理
import asyncio

async def async_chain_call():
    tasks = [chain.arun(input_text) for input_text in inputs]
    results = await asyncio.gather(*tasks)
    return results
```

## 常见问题

### Q: 如何选择合适的LLM模型？
A: 根据应用场景选择：
- 简单文本生成：GPT-3.5
- 复杂推理任务：GPT-4
- 本地部署：考虑使用Llama等开源模型

### Q: 如何处理长文本？
A: 使用文本分割器将长文档分成小块：
```python
from langchain.text_splitter import RecursiveCharacterTextSplitter

splitter = RecursiveCharacterTextSplitter(
    chunk_size=2000,
    chunk_overlap=200,
    length_function=len
)
```

### Q: 如何优化响应速度？
A:
- 使用向量数据库进行相似度搜索
- 实现缓存机制
- 使用异步调用
- 优化提示模板

## 总结

LangChain提供了构建AI应用所需的全部工具：

1. **模块化设计**: 可以灵活组合不同组件
2. **丰富的集成**: 支持多种LLM和数据库
3. **强大的功能**: 从简单链到复杂代理
4. **活跃的社区**: 持续更新和改进

开始使用LangChain，只需要安装包并按照示例代码即可快速上手！