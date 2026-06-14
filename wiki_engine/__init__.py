"""
LLM Wiki Engine - 一个最小化、可扩展的 LLM 驱动 wiki 系统。
============================================================

（中文说明 / Chinese）
这个包实现了 llm-wiki.md 中的核心思想。简单来说：
  你提供原始资料（raw/*.md） →  LLM 自动阅读、总结、交叉引用  →  生成结构化的 wiki（wiki/*.md）

三个核心操作：
  - Ingest（摄入）: 将新资料处理成结构化的 wiki 页面
  - Query（查询） : 在 wiki 中搜索并综合回答你的问题
  - Lint（检查）  : 对整个 wiki 进行健康检查，找出矛盾、过时信息、缺失内容

使用方式（Usage）:
    from wiki_engine import WikiEngine

    engine = WikiEngine("config.yaml")
    engine.ingest("raw/my-article.md")
    answer = engine.query("What is the main argument?")
    issues = engine.lint()

（English）
This package implements the core ideas from llm-wiki.md:
- Ingest: Process source documents into structured wiki pages
- Query:  Answer questions by synthesizing across wiki pages
- Lint:   Health-check the wiki for issues and gaps
"""

# ------------------------------------------------------------------
# Python 模块导入说明（C++ 程序员视角）:
#
# 在 Python 中，from .xxx import YYY 的 "." 表示"从当前包（同一目录）导入"。
# 类比 C++ 的 #include "xxx.h"，但是：
#   - Python 不需要头文件，直接导入就能用
#   - from .engine import WikiEngine 的意思是：
#     从同目录的 engine.py 文件中，只导入 WikiEngine 这个类
#   - 也可以 import wiki_engine.engine 然后 wiki_engine.engine.WikiEngine()
#
# __all__ 是个特殊变量：控制 from wiki_engine import * 时导出哪些名字。
# 不定义 __all__ 的话，import * 会导出所有不以下划线开头的名字。
# ------------------------------------------------------------------
from .engine import WikiEngine
from .llm_client import BaseLLMClient, AnthropicClient, DeepSeekClient, create_llm_client
from .indexer import IndexManager
from .logger import LogManager

__all__ = [
    "WikiEngine",
    "BaseLLMClient", "AnthropicClient", "DeepSeekClient", "create_llm_client",
    "IndexManager", "LogManager",
]
