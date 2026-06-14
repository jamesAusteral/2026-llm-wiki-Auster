"""
LLM 客户端 —— 多 Provider 封装，对外提供统一接口。
===================================================

（中文说明）
这个模块是整个系统的"大脑接口"——所有与 LLM 的通信都在这里。

最重要的概念：SYSTEM PROMPT 就是这个系统的"代码"。
你不是用 C++/Python 写逻辑，而是用自然语言写指令（prompt）。
LLM 阅读指令后执行 —— 就像编译器读你的 C++ 代码然后生成机器码一样。

架构设计（多态 / 工厂模式）：
  BaseLLMClient        ← 抽象基类，包含所有 system prompt 和公共逻辑
  ├── DeepSeekClient   ← 通过 OpenAI SDK 调用 DeepSeek
  └── AnthropicClient  ← 通过 Anthropic SDK 调用 Claude

  create_llm_client()  ← 工厂函数，根据 config.yaml 选择具体 provider

  对 engine 来说，它只知道 self.llm.chat(...) 这一个接口。
  具体背后是 DeepSeek 还是 Claude，engine 完全不关心。这就是多态的好处。

如何添加新的 LLM Provider（比如 OpenAI、Ollama 等）：
  1. 新建一个继承 BaseLLMClient 的类
  2. 实现 _call_api() 这一个方法
  3. 在 create_llm_client() 里加一个 elif 分支
  4. 完事。engine 一行都不用改。

（English）
LLM Client — Multi-provider wrapper with a unified interface.

This module defines:
- BaseLLMClient:    Abstract base with all system prompts and shared logic.
- AnthropicClient:  Calls Claude via the Anthropic SDK.
- DeepSeekClient:   Calls DeepSeek via the OpenAI SDK.
- create_llm_client(): Factory that picks the right client from config.yaml.

HOW TO ADD A NEW PROVIDER:
1. Create a new class inheriting from BaseLLMClient.
2. Implement `_call_api(system_prompt, user_message) -> Optional[str]`.
3. Handle provider-specific: SDK import, API key env var, error types.
4. Add a branch in `create_llm_client()` to return your new class.
"""

import os
from abc import ABC, abstractmethod  # ABC = Abstract Base Class，Python 的抽象基类机制
from typing import Optional          # 类型注解


# ==========================================================================
# 抽象基类 —— 所有 system prompt 和公共逻辑都在这里
# BASE CLASS — All system prompts and shared logic live here
# ==========================================================================

class BaseLLMClient(ABC):
    """
    所有 LLM Provider 的抽象基类。

    包含：
      - 定义 wiki 维护者行为的 System Prompt（这是系统的核心！）
      - 每种操作的 Prompt 模板（ingest / query / lint）
      - 初始化逻辑（读 config、检查 API key）
      - 公开的 chat() / ingest_source() / answer_query() / lint_wiki() 方法

    子类只需要实现两个抽象方法：
      - _call_api()               : 实际调用 API
      - _get_api_key_env_name()   : 返回 API key 的环境变量名

    Abstract base for all LLM providers. Subclasses only need to implement:
    - _call_api(system_prompt, user_message) -> Optional[str]
    - _get_api_key_env_name() -> str
    """

    # ==================================================================
    # SYSTEM PROMPTS —— 这是整个系统的"源代码"
    # 这些 prompt 定义了 LLM 应该如何行为。修改它们就是"修改系统逻辑"。
    # 这些是 provider 无关的 —— DeepSeek 和 Claude 都能理解同样的指令。
    # ==================================================================

    # ---- 基础系统 prompt：定义 LLM 的"角色"和"行为准则" ----
    BASE_SYSTEM_PROMPT = """You are a disciplined wiki maintainer. Your job is to build and maintain a
structured, interlinked knowledge base in markdown format.

Core principles you must follow:
1. BE PRECISE: Extract specific claims, data points, and arguments. Don't be vague.
2. BE CONSISTENT: Use the same terminology across pages. Link related concepts.
3. NOTE CONTRADICTIONS: When new information conflicts with existing claims, flag it.
4. CITE SOURCES: Always reference which source document information came from.
5. STAY STRUCTURED: Use the wiki's naming conventions and page templates.

The wiki you maintain lives in the `wiki/` directory. Source documents are in
`raw/` and are immutable — you read them but never modify them.

Special files:
- `wiki/index.md` — catalog of all wiki pages, organized by category
- `wiki/log.md` — chronological record of all operations

Your output will be processed by the wiki engine and written to the appropriate
files. Always output in the exact format requested by the current operation."""

    # ---- Ingest（摄入）操作的 prompt 模板 ----
    # {source_path} {source_content} {wiki_index} 是占位符，
    # 在运行时会被 Python 的 .format() 替换成实际内容
    INGEST_PROMPT_TEMPLATE = """INGEST OPERATION — Process a new source document into the wiki.

Source file: {source_path}
Source content:
---
{source_content}
---

Current wiki index (to understand what already exists):
---
{wiki_index}
---

Your task:
1. Analyze the source document. Identify: key entities, main concepts, core arguments,
   important data points, and how this relates to what's already in the wiki.

2. Output a structured ingest result in the following format:

---INGEST RESULT---
## Summary
[A 2-3 paragraph summary of this source's key content]

## New Pages
[For each new wiki page you want to create, output:]
### PAGE: <filename.md>
### TITLE: <Page Title>
### CATEGORY: <entity|concept|source|topic>
---
[Page content in markdown. Include YAML frontmatter with tags, date, source.]
---

## Page Updates
[For each existing wiki page that should be updated with new info:]
### UPDATE: <existing-filename.md>
### CHANGE: <brief description of what changed>
---
[The new section or revised content to add to the page]
---

## Cross-References
[List any new connections you discovered. Format:]
- [[page-a.md]] links to [[page-b.md]] because: <reason>

## Contradictions
[List any conflicts between this source and existing wiki content, or "None found."]
---END INGEST RESULT---

IMPORTANT RULES:
- Create entity pages for important named things (people, organizations, places)
- Create concept pages for important ideas or frameworks
- Always create a source summary page for the ingested document itself
- Link to existing pages using [[wikilink]] syntax
- Every page MUST start with YAML frontmatter. The VERY FIRST CHARACTER of the
  page must be a hyphen (-), starting the opening --- delimiter. Like this:

  ---
  title: Page Title
  category: concept
  date: 2026-06-10
  source: source-filename.md
  tags: [tag1, tag2]
  ---
  # Page Title

  WRONG (missing opening ---):          CORRECT (both --- required):
    title: Foo                            ---
    category: bar                         title: Foo
    ---                                   category: bar
                                          ---
  DO NOT wrap in a code block. NO ```yaml. Just bare --- on the first line.
- If a topic is already covered in the wiki, UPDATE existing pages rather than
  creating duplicates
- Be thorough — a single source might generate 3-10 new or updated pages"""

    # ---- Query（查询）操作的 prompt 模板 ----
    QUERY_PROMPT_TEMPLATE = """QUERY OPERATION — Answer a question using the wiki.

Question: {question}

Relevant wiki pages (found by searching the index and content):
---
{wiki_pages}
---

Your task:
1. Read the provided wiki pages carefully.
2. Synthesize an answer to the question based on what's in the wiki.
3. Cite specific pages as sources for each claim.
4. If the wiki doesn't have enough information, say so honestly and suggest
   what kind of source would help fill the gap.

Output your answer in this format:

---QUERY RESULT---
## Answer
[Your synthesized answer, with citations like [[page.md]] for each key claim]

## Sources Used
- [[page1.md]] — <what this page contributed to the answer>
- [[page2.md]] — <what this page contributed>

## Confidence
<high|medium|low> — <brief explanation of how well the wiki covers this>

## Suggested Follow-ups
- [Question or source that would deepen this answer]
- [Another direction to explore]

## Save as Wiki Page?
### SHOULD_SAVE: <yes|no>
### SUGGESTED_FILENAME: <filename.md>  (only if SHOULD_SAVE is yes)
### SUGGESTED_CATEGORY: <entity|concept|topic|comparison>  (only if yes)
---END QUERY RESULT---

If SHOULD_SAVE is yes, the engine will offer to save this answer as a permanent
wiki page so your exploration compounds over time."""

    # ---- Lint（检查）操作的 prompt 模板 ----
    LINT_PROMPT_TEMPLATE = """LINT OPERATION — Health-check the wiki.

Full wiki content (all pages):
---
{wiki_content}
---

Wiki index:
---
{wiki_index}
---

Your task: Systematically check the wiki for issues. For each category below,
report problems you find, or state "No issues found."

Output in this format:

---LINT RESULT---
## Contradictions
[Claims that conflict between pages. For each:]
- In [[page-a.md]]: "..." vs in [[page-b.md]]: "..." → <resolution suggestion>

## Stale Content
[Claims that seem outdated or need revisiting. For each:]
- [[page.md]]: "<claim>" — <why it might be stale>

## Orphan Pages
[Pages with no incoming links from other pages:]
- [[orphan-page.md]] — <suggested connection>

## Missing Pages
[Important concepts/entities mentioned in the wiki but lacking their own page:]
- "<term>" mentioned in [[page.md]] — deserves its own page because: <reason>

## Missing Cross-References
[Pages that should link to each other but don't:]
- [[page-a.md]] should link to [[page-b.md]] because: <reason>

## Knowledge Gaps
[Topics the wiki barely covers. Suggest specific sources to find:]
- Gap: <topic> — Suggested source: <type of document to look for>

## Structural Issues
[Problems with naming, organization, or format:]
- [[page.md]]: <issue description>
---END LINT RESULT---"""

    # ==================================================================
    # 初始化 —— __init__ 等价于 C++ 的构造函数
    # ==================================================================

    def __init__(self, config: dict):
        """
        从 config.yaml 的 'llm' 段初始化。

        Initialize from config.yaml's 'llm' section.

        Args:
            config: 完整的配置 dict。我们读 config['llm'] 来获取设置。
        """
        # config.get("llm", {}) 安全读取：
        # 如果 config 里有 "llm" key，返回对应的值（也是一个 dict）
        # 如果没有，返回空字典 {}（第二个参数是默认值）
        llm_config = config.get("llm", {})

        # 从 llm_config 中取出各项设置。.get(key, default) 模式：
        # 如果 key 存在就取值，否则用 default
        self.max_tokens = llm_config.get("max_tokens", 4096)
        self.temperature = llm_config.get("temperature", 0.2)

        # _warned 标记：API key 缺失时只警告一次（避免每次操作都打印警告）
        self._warned = False

    # ==================================================================
    # 公开 API —— 这些是 engine 调用的方法
    # 每个方法做两件事：1) 用模板拼好 prompt  2) 调用 self.chat()
    # ==================================================================

    def chat(self, system_prompt: str, user_message: str) -> Optional[str]:
        """
        发送消息给 LLM，返回回复文本。

        这是整个系统对外暴露的唯一接口。engine 只需要知道这个方法。
        所有 provider 的具体差异都隐藏在这个方法背后。

        Send a message to the LLM and return the response text.

        流程：
          1. 检查 API key 是否存在
          2. 如果有 key → 调用 _call_api()（子类实现的网络请求）
          3. 如果没有 key → 打印 prompt 供用户手动复制使用（prompt-only 模式）
        """
        api_key = self._get_api_key()
        if not api_key:
            return self._fallback_prompt_only(system_prompt, user_message)

        return self._call_api(system_prompt, user_message, api_key)

    def ingest_source(self, source_path: str, source_content: str,
                      wiki_index: str) -> Optional[str]:
        """
        处理一个源文件，准备摄入 wiki。

        这个方法的逻辑很简单：
          1. 取 INGEST_PROMPT_TEMPLATE 模板
          2. 把 {source_path} {source_content} {wiki_index} 替换成实际内容
          3. 调用 self.chat()，传入基础 system prompt + 拼好的用户消息

        Process a source document for ingestion. (Builds prompt → chat)
        """
        # .format() 是 Python 字符串的模板替换方法。
        # 把模板里的 {变量名} 替换成关键字参数的值。
        # 类比 C++: std::format(template, fmt::arg("source_path", path), ...)
        user_message = self.INGEST_PROMPT_TEMPLATE.format(
            source_path=source_path,
            source_content=source_content,
            wiki_index=wiki_index,
        )
        return self.chat(self.BASE_SYSTEM_PROMPT, user_message)

    def answer_query(self, question: str, wiki_pages: str) -> Optional[str]:
        """用 wiki 页面回答一个问题。（拼 prompt → 调 chat）"""
        user_message = self.QUERY_PROMPT_TEMPLATE.format(
            question=question,
            wiki_pages=wiki_pages,
        )
        return self.chat(self.BASE_SYSTEM_PROMPT, user_message)

    def lint_wiki(self, wiki_content: str, wiki_index: str) -> Optional[str]:
        """对整个 wiki 做健康检查。（拼 prompt → 调 chat）"""
        user_message = self.LINT_PROMPT_TEMPLATE.format(
            wiki_content=wiki_content,
            wiki_index=wiki_index,
        )
        return self.chat(self.BASE_SYSTEM_PROMPT, user_message)

    # ==================================================================
    # 抽象方法 —— 子类必须实现
    # @abstractmethod 装饰器标记这些是"纯虚函数"（C++ 的 virtual ... = 0）
    # ==================================================================

    @abstractmethod
    def _call_api(self, system_prompt: str, user_message: str,
                  api_key: str) -> Optional[str]:
        """
        实际执行 API 调用。每个 provider 的实现不同。

        Make the actual API call. Provider-specific implementation.

        Args:
            system_prompt: system 角色的指令
            user_message:  user 角色的具体任务
            api_key:       API 密钥（已经检查过非空）
        Returns:
            LLM 返回的文本，失败时返回 None
        """
        ...  # Python 中 ... 等价于 pass，表示"什么都不做"（占位符）

    @abstractmethod
    def _get_api_key_env_name(self) -> str:
        """返回这个 provider 的 API key 环境变量名（如 "DEEPSEEK_API_KEY"）。"""
        ...

    # ==================================================================
    # 共享的辅助方法
    # ==================================================================

    def _get_api_key(self) -> Optional[str]:
        """
        从环境变量获取 API key。key 缺失时警告一次。

        Get API key from env var. Warn once if not set.
        """
        env_name = self._get_api_key_env_name()
        # os.environ 是一个 dict-like 对象，存了所有环境变量
        # .get() 安全取值，key 不存在返回 None
        api_key = os.environ.get(env_name)

        if not api_key and not self._warned:
            # 首次发现没有 key，打印一次警告
            print(f"⚠  Warning: {env_name} not set in environment.")
            print(f"   Set it with: export {env_name}='your-key-here'")
            print(f"   The wiki engine will work in 'prompt-only' mode — it will")
            print(f"   print the prompts but won't call the API.\n")
            self._warned = True  # 设置标记，下次不再打印

        return api_key

    def _fallback_prompt_only(self, system_prompt: str,
                              user_message: str) -> None:
        """
        没有 API key 时的 fallback：打印 prompt 供用户手动复制使用。

        Print the prompt so the user can copy-paste it to an LLM manually.
        """
        print("\n" + "=" * 60)
        print("  PROMPT-ONLY MODE (no API key configured)")
        print("  Copy the text below to your LLM manually.")
        print("=" * 60)
        # Python 字符串切片: s[:500] 取前 500 个字符
        print("\n--- SYSTEM PROMPT (first 500 chars) ---")
        print(system_prompt[:500] + "..." if len(system_prompt) > 500 else system_prompt)
        print("\n--- USER MESSAGE (first 1000 chars) ---")
        print(user_message[:1000] + "..." if len(user_message) > 1000 else user_message)
        print("\n" + "=" * 60)
        return None


# ==========================================================================
# DeepSeek 客户端 —— 使用 OpenAI SDK
# DeepSeek 的 API 和 OpenAI 格式兼容，所以直接用 openai 这个 Python 包
# ==========================================================================

class DeepSeekClient(BaseLLMClient):
    """
    DeepSeek 客户端。使用 OpenAI Python SDK 调用 DeepSeek API。

    技术原理：DeepSeek 的 HTTP API 和 OpenAI 的格式完全兼容。
    所以我们用 OpenAI 的 SDK，但把 base_url 指向 DeepSeek 的服务器。
    这是 DeepSeek 官方推荐的用法。

    设置方法：
        pip install openai
        export DEEPSEEK_API_KEY="sk-..."

    可用模型：
        - deepseek-chat      （通用，推荐日常使用）
        - deepseek-reasoner  （推理增强，更慢更贵）

    Calls DeepSeek via the OpenAI Python SDK.
    DeepSeek's API is OpenAI-compatible.
    """

    def __init__(self, config: dict):
        # super().__init__(config) 调用父类的 __init__，初始化 max_tokens 等公共属性
        # 类比 C++: BaseLLMClient::BaseLLMClient(config)
        super().__init__(config)

        llm_config = config.get("llm", {})
        ds_config = llm_config.get("deepseek", {})  # config['llm']['deepseek'] 段

        # 如果没有配置具体模型，用 deepseek-chat 作为默认
        # .get(key, default) 的 default 可以是非 dict 值，这里是一个字符串
        self.model = ds_config.get("model", "deepseek-chat")
        self.base_url = ds_config.get("base_url", "https://api.deepseek.com")

    def _get_api_key_env_name(self) -> str:
        """DeepSeek 的 API key 存在 DEEPSEEK_API_KEY 环境变量中"""
        return "DEEPSEEK_API_KEY"

    def _call_api(self, system_prompt: str, user_message: str,
                  api_key: str) -> Optional[str]:
        """
        通过 OpenAI SDK 调用 DeepSeek API。

        DeepSeek 使用标准的 OpenAI chat 格式：
          - messages 是一个 list，每个元素是 {"role": "...", "content": "..."}
          - system prompt 是 role="system" 的消息
          - 用户任务是 role="user" 的消息

        Call DeepSeek's chat completions API using the OpenAI SDK.
        DeepSeek uses the standard OpenAI chat format.
        """
        # 懒加载（lazy import）：只在真正需要调用 API 时才 import openai
        # 好处：即使没装 openai 包，index/log/--help 这些命令也能正常工作
        try:
            from openai import OpenAI
        except ImportError:
            print("=" * 60)
            print("  Missing dependency: openai")
            print("  Install it with: pip install openai")
            print("=" * 60)
            return None

        try:
            # 创建 OpenAI 客户端，但指向 DeepSeek 的 API 地址
            # base_url 是关键参数 —— 这就是"OpenAI SDK 也能调 DeepSeek"的原因
            client = OpenAI(
                api_key=api_key,
                base_url=self.base_url,
            )

            # 调用 chat.completions.create()
            # messages 是一个字典列表，每个字典有 role 和 content 两个字段
            # 这和 HTTP POST body 的 JSON 结构一一对应
            response = client.chat.completions.create(
                model=self.model,          # 如 "deepseek-chat"
                max_tokens=self.max_tokens,  # 最大输出 token 数
                temperature=self.temperature,  # 随机性：0=确定，1=创造
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
            )

            # 从 OpenAI 格式的响应中提取文本
            # response.choices 是一个列表，通常只有一个元素
            # .message.content 就是 LLM 返回的文本
            if response.choices and len(response.choices) > 0:
                content = response.choices[0].message.content
                return content if content else None

            print("✗ DeepSeek returned an empty response.")
            return None

        except Exception as e:
            # Python 的 except Exception as e: 捕获所有异常
            # 类比 C++ 的 catch (const std::exception& e)
            print(f"✗ DeepSeek API error: {e}")
            return None


# ==========================================================================
# Anthropic 客户端 —— 使用 Anthropic SDK
# ==========================================================================

class AnthropicClient(BaseLLMClient):
    """
    Claude 客户端。使用 Anthropic Python SDK。

    注意：Anthropic 的 API 格式和 OpenAI 不同！
      - system 是顶级参数（不在 messages 列表里）
      - messages 里只有 user 和 assistant 角色
      - 返回值是 ContentBlock 对象列表，不是简单的字符串

    Calls Claude via the Anthropic Python SDK.

    Setup:
        pip install anthropic
        export ANTHROPIC_API_KEY="sk-ant-..."

    Models:
        - claude-sonnet-4-6  (good balance — recommended)
        - claude-opus-4-8    (most capable)
        - claude-haiku-4-5   (fast and cheap)
    """

    def __init__(self, config: dict):
        super().__init__(config)
        llm_config = config.get("llm", {})
        anth_config = llm_config.get("anthropic", {})
        self.model = anth_config.get("model", "claude-sonnet-4-6")

    def _get_api_key_env_name(self) -> str:
        return "ANTHROPIC_API_KEY"

    def _call_api(self, system_prompt: str, user_message: str,
                  api_key: str) -> Optional[str]:
        """
        通过 Anthropic SDK 调用 Claude API。

        和 DeepSeek 的关键区别：
          - system 是 messages.create() 的顶级参数，不在 messages 列表里
          - 返回的 content 是 ContentBlock 对象列表，不是简单的 text 字段

        Call Anthropic's Messages API using the Anthropic SDK.
        """
        try:
            import anthropic
        except ImportError:
            print("=" * 60)
            print("  Missing dependency: anthropic")
            print("  Install it with: pip install anthropic")
            print("=" * 60)
            return None

        try:
            client = anthropic.Anthropic(api_key=api_key)

            response = client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                system=system_prompt,  # ← 注意：system 是顶级参数，不在 messages 里！
                messages=[
                    {"role": "user", "content": user_message}
                ],
            )

            # Anthropic 的响应格式是 ContentBlock 对象列表
            # 每个 block 可能是 text 类型、tool_use 类型等
            # 我们只取 text 类型的 block
            #
            # 这一行是 Python 的"列表推导式"（list comprehension）：
            # [block.text for block in response.content if block.type == "text"]
            # 读法：对于 response.content 中的每个 block，
            #       如果 block.type == "text"，就把 block.text 放入结果列表
            # 类比 C++:
            #   vector<string> texts;
            #   for (auto& block : response.content)
            #       if (block.type == "text") texts.push_back(block.text);
            text_blocks = [
                block.text
                for block in response.content
                if block.type == "text"
            ]
            return "\n".join(text_blocks) if text_blocks else None

        except anthropic.APIError as e:
            print(f"✗ Anthropic API error: {e}")
            return None
        except Exception as e:
            print(f"✗ Unexpected error calling Anthropic: {e}")
            return None


# ==========================================================================
# 工厂函数 —— 根据 config.yaml 创建正确的客户端
# ==========================================================================

def create_llm_client(config: dict) -> BaseLLMClient:
    """
    工厂函数：根据 config.yaml 中 llm.provider 的值，创建对应的客户端。

    这是经典的设计模式——"工厂模式"（Factory Pattern）。
    调用者不需要知道具体是哪个类，只需要拿到一个符合 BaseLLMClient 接口的对象。

    Factory function: create the correct LLM client based on config.yaml.

    Reads config['llm']['provider'] and returns the appropriate client.
    Defaults to DeepSeek if not specified.

    Usage:
        client = create_llm_client(config)
        result = client.ingest_source(...)

    How to add a new provider:
        1. Create a new class inheriting BaseLLMClient
        2. Add an `elif provider == "xxx"` branch here
        3. Add any config under config['llm']['xxx'] in config.yaml
    """
    # 多层 dict.get() 安全读取嵌套配置：
    # config.get("llm", {}) — 如果没有 "llm" 键，返回空 dict
    # .get("provider", "deepseek") — 如果没配 provider，默认 deepseek
    provider = config.get("llm", {}).get("provider", "deepseek")

    if provider == "anthropic":
        return AnthropicClient(config)
    elif provider == "deepseek":
        return DeepSeekClient(config)
    else:
        print(f"⚠  Unknown provider '{provider}' in config. Falling back to DeepSeek.")
        return DeepSeekClient(config)
