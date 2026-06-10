"""
LLM Wiki Engine - A minimal, extensible wiki system powered by LLMs.

This package implements the core ideas from llm-wiki.md:
- Ingest: Process source documents into structured wiki pages
- Query:  Answer questions by synthesizing across wiki pages
- Lint:   Health-check the wiki for issues and gaps

Usage:
    from wiki_engine import WikiEngine

    engine = WikiEngine("config.yaml")
    engine.ingest("raw/my-article.md")
    answer = engine.query("What is the main argument?")
    issues = engine.lint()
"""

from .engine import WikiEngine
from .llm_client import LLMClient
from .indexer import IndexManager
from .logger import LogManager

__all__ = ["WikiEngine", "LLMClient", "IndexManager", "LogManager"]
