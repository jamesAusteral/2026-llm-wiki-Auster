"""
Wiki Engine —— 所有 wiki 操作的核心编排器（Orchestrator）。
=========================================================

（中文说明）
这是整个系统的"指挥中心"。它负责协调各个组件完成任务：

  LLM Client      → 调用 LLM（DeepSeek / Claude）来做"脑力活"
  IndexManager    → 维护 wiki/index.md（目录）
  LogManager      → 维护 wiki/log.md（操作日志）
  File I/O        → 读源文件，写 wiki 页面文件

三个核心操作的流水线（Pipeline）：

  INGEST:  读源文件 → 调 LLM 分析 → 解析 LLM 输出 → 写新页面 → 更新 index → 记 log
  QUERY:   搜 index → 读相关页面 → 调 LLM 综合 → 显示答案 → （可选）保存为页面
  LINT:    读所有页面 → 调 LLM 检查 → 显示报告

设计原则（DESIGN PRINCIPLE）：
  引擎（Python 代码）做"体力活"——文件 I/O、文本解析、index 维护、log 记录。
  LLM 做"脑力活"——理解内容、发现联系、写文章。
  这种分工让系统清晰、易理解、易修改。

  类比编译器：引擎就像编译器的 Driver，LLM 就像优化 Pass。
  引擎负责调度（读文件 → 传给 Pass → 收集结果 → 写输出），
  LLM 负责真正的"智能"转换（IR → 优化后 IR）。

扩展点（代码中用 🔧 EXTENSION POINT 标记）：
  - 添加新操作（如 compare 对比两个页面）
  - 添加输出格式（幻灯片、图表等）
  - ingest 时做 web 搜索来补充上下文
  - 加审核步骤（写入前让用户审核 LLM 的修改）
  - 批量摄入（已实现：ingest_directory()）

（English）
Wiki Engine - The core orchestrator for all wiki operations.

This is the main class that ties everything together. It coordinates:
- LLM Client:   Calls the LLM to do the thinking
- IndexManager: Maintains wiki/index.md
- LogManager:   Maintains wiki/log.md 
- File I/O:     Reads sources, writes wiki pages

The three main operations are ingest(), query(), and lint(). Each follows
a clear pipeline:

  INGEST:  read source → call LLM → parse result → write pages → update index → log
  QUERY:   search index → read pages → call LLM → display answer → optionally save
  LINT:    read all pages → call LLM → display report

DESIGN PRINCIPLE: The engine does the mechanical work (file I/O, parsing,
bookkeeping). The LLM does the intellectual work (understanding content,
finding connections, writing prose).
"""

import os
import re    # 正则表达式，用于解析 LLM 的结构化输出
import yaml  # YAML 解析器，读取 config.yaml
from pathlib import Path
from typing import Optional

# 从同目录的其他模块导入。.llm_client 的 "." 表示当前包。
# create_llm_client 是工厂函数，根据 config 选择 DeepSeek 或 Anthropic
from .llm_client import create_llm_client
from .indexer import IndexManager
from .logger import LogManager


class WikiEngine:
    """
    主引擎类。创建一个实例，然后调用它的三个方法。

    使用方式：
        engine = WikiEngine("config.yaml")
        engine.ingest("raw/my-article.md")     # 摄入资料
        answer = engine.query("问题？")         # 提问
        issues = engine.lint()                  # 健康检查

    The main wiki engine. Create one instance and use its three main methods.
    """

    def __init__(self, config_path: str = "config.yaml"):
        """
        初始化引擎。

        Python 的 __init__ 等价于 C++ 构造函数。它做的几件事：
        1. 用 yaml.safe_load() 读取 config.yaml，得到一个嵌套的 dict
        2. 解析各种路径（raw/、wiki/ 等），把相对路径转成绝对路径
        3. 创建三个子组件：LLM 客户端、Index 管理器、Log 管理器

        Initialize the wiki engine.

        Args:
            config_path: YAML 配置文件的路径（默认 "config.yaml"）
        """
        # ---- 读取配置文件 ----
        # yaml.safe_load() 把 YAML 文本解析成 Python 的 dict/list 结构。
        # 例如 config["paths"]["raw_dir"] 就能取到 "raw" 这个字符串。
        # with open() as f: 是 Python 的 RAII 模式，离开 with 块自动关闭文件。
        with open(config_path, "r", encoding="utf-8") as f:
            self.config = yaml.safe_load(f)

        # ---- 记录 config 文件所在的目录 ----
        # os.path.abspath() 转绝对路径，os.path.dirname() 取目录部分
        # 这样后续所有相对路径都相对于 config 文件所在目录解析
        self.config_dir = os.path.dirname(os.path.abspath(config_path))

        # ---- 解析各种路径 ----
        # config.get("paths", {}) 是安全读取：如果没有 "paths" 这个 key，返回 {}
        # 然后对 {} 再 .get("raw_dir", "raw")，key 不存在返回 "raw"
        # 两层防御，确保程序不会因为配置缺失而崩溃
        paths = self.config.get("paths", {})
        self.raw_dir = self._resolve_path(paths.get("raw_dir", "raw"))
        self.wiki_dir = self._resolve_path(paths.get("wiki_dir", "wiki"))

        # ---- 初始化子组件 ----
        # create_llm_client() 是工厂函数（在 llm_client.py 末尾定义）。
        # 它根据 config['llm']['provider'] 的值决定创建 DeepSeekClient 还是 AnthropicClient。
        # 引擎不需要知道具体用了哪个 provider，只通过 self.llm.chat(...) 调用。
        self.llm = create_llm_client(self.config)
        self.index = IndexManager(self.config)
        self.log = LogManager(self.config)

    # ==================================================================
    # 公开 API —— 三个核心操作
    # PUBLIC API — The three main operations
    # ==================================================================

    def ingest(self, source_path: str) -> bool:
        """
        摄入一个新源文件，将其内容整合进 wiki。

        这是 llm-wiki.md 中描述的核心流程。每一步都是同步执行的
        （等 LLM 返回后才能继续下一步，因为解析需要 LLM 的输出）。

        Process a new source document and integrate it into the wiki.

        流程（9 步）：
          1. 读取源文件内容
          2. 获取当前 wiki 的 index（让 LLM 了解已有内容）
          3. 调用 LLM 分析源文件（这是最耗时的一步，取决于 API 速度）
          4. 解析 LLM 的结构化输出（正则匹配）
          5. 创建新 wiki 页面（写到 wiki/ 目录）
          6. 更新已有 wiki 页面（追加新内容）
          7. 更新 index.md（添加新页面条目）
          8. 追加 log.md（记录操作）
          9. 打印摘要（新建了多少页面、更新了多少页面等）

        Args:
            source_path: 源文件路径（相对或绝对都行）

        Returns:
            成功返回 True，失败返回 False
        """
        # Python 的 print(f"...{var}...") 中 f 表示 f-string，{} 里可以直接写变量
        print(f"\n📥 Ingesting: {source_path}")
        print("-" * 60)  # "*" * 60 生成 60 个横线，作为视觉分隔

        # ---- Step 1: 读取源文件 ----
        if not os.path.exists(source_path):
            print(f"✗ Source file not found: {source_path}")
            return False

        source_content = self._read_file(source_path)
        if not source_content:
            print(f"✗ Source file is empty: {source_path}")
            return False

        # os.path.basename() 取文件名（去掉路径部分）
        source_name = os.path.basename(source_path)
        print(f"   Read {len(source_content)} characters from {source_name}")

        # ---- Step 2: 获取当前 wiki 的 index ----
        # 这样 LLM 在做 ingest 时就知道 wiki 里已经有什么页面了
        wiki_index = self.index.read()
        print(f"   Current wiki has {len(self.index.get_all_page_files())} pages")

        # ---- Step 3: 调用 LLM 分析源文件 ----
        # self.llm.model 是当前使用的模型名（如 "deepseek-chat"）
        print(f"   Calling {self.llm.model} to analyze the source...")

        # 注意：这里只传文件名（source_name），不传完整路径。
        # LLM 不需要知道文件在 raw/ 的哪个子目录，只需要知道"引用了哪个源文件"
        llm_result = self.llm.ingest_source(
            source_path=source_name,
            source_content=source_content,
            wiki_index=wiki_index,
        )

        if not llm_result:
            print("✗ LLM call failed. Ingest aborted.")
            return False

        # ---- Step 4: 解析 LLM 的输出 ----
        # LLM 的输出是一大段文本（不是 JSON！），引擎用正则找出
        # "### PAGE:"、"### UPDATE:" 等标记，提取出结构化数据。
        # 这是 AI 应用中的常见模式：LLM 输出半结构化文本 → 正则解析
        parsed = self._parse_ingest_result(llm_result)
        if not parsed:
            print("✗ Failed to parse LLM output. Raw output saved for debugging.")
            debug_path = os.path.join(self.wiki_dir, "_ingest_debug.txt")
            self._write_file(debug_path, llm_result)
            print(f"   Debug output saved to: {debug_path}")
            return False

        # ---- Step 5: 创建新 wiki 页面 ----
        # parsed["new_pages"] 是一个 dict 列表，每个 dict 描述一个要创建的新页面
        created_files = []
        for page in parsed.get("new_pages", []):
            # .get("new_pages", []) 的安全模式：如果 key 不存在，返回空列表 []
            filepath = self._write_wiki_page(
                page["filename"], page["content"]
            )
            if filepath:
                created_files.append(filepath)
                print(f"   ✓ Created: {page['filename']}")

        # ---- Step 6: 更新已有 wiki 页面 ----
        # 有些摄入操作不是创建新页面，而是给已有页面追加内容
        updated_files = []
        for update in parsed.get("updates", []):
            filename = update.get("filename")
            new_content = update.get("content", "")
            if filename and new_content:
                filepath = self._update_wiki_page(filename, new_content)
                if filepath:
                    updated_files.append(filepath)
                    print(f"   ✓ Updated: {filename}")

        # ---- Step 7: 更新 index ----
        # 收集所有新页面的信息，传给 index.update()
        index_updates = []
        for page in parsed.get("new_pages", []):
            index_updates.append({
                "filename": page["filename"],
                "title": page.get("title", page["filename"]),
                "category": page.get("category", "sources"),
                "summary": page.get("summary", ""),
            })

        # 收集已更新页面的新摘要（如果有的话）
        updated_index_entries = []
        for update in parsed.get("updates", []):
            if update.get("new_summary"):
                updated_index_entries.append({
                    "filename": update["filename"],
                    "new_summary": update["new_summary"],
                })

        if index_updates or updated_index_entries:
            self.index.update(index_updates, updated_index_entries)
            print(f"   ✓ Updated index")

        # ---- Step 8: 追加 log ----
        # 构建日志详情
        details = []
        if created_files:
            details.append(f"Created: {', '.join(created_files)}")
        if updated_files:
            details.append(f"Updated: {', '.join(updated_files)}")
        if parsed.get("cross_refs"):
            details.append(f"Cross-refs: {len(parsed['cross_refs'])} new links")
        if parsed.get("contradictions"):
            c = parsed["contradictions"]
            # 排除 "None found." 这种假阳性
            if c != "None found." and c != "None found":
                details.append(f"Contradictions flagged: {c[:200]}")

        self.log.add_entry(
            operation="ingest",
            title=source_name,
            # "\n".join(list) 用换行拼接列表元素
            details="\n".join(details) if details else None,
        )

        # ---- Step 9: 打印摘要 ----
        print("-" * 60)
        print(f"✅ Ingest complete!")
        print(f"   Created {len(created_files)} pages, updated {len(updated_files)} pages")
        if parsed.get("cross_refs"):
            print(f"   Found {len(parsed['cross_refs'])} new cross-references")
        if parsed.get("contradictions"):
            print(f"   Contradictions: {parsed['contradictions'][:200]}")

        return True

    def ingest_directory(self, dir_path: str, recursive: bool = True,
                         sort_by: str = "name") -> dict:
        """
        批量摄入目录中的所有 markdown/txt 文件。

        和单文件 ingest() 的核心区别：文件是逐个摄入的，不是并行的。
        这意味着第 N 个文件摄入时，wiki 里已经有了前 N-1 个文件的知识。
        LLM 会利用这些已有知识来建立交叉引用 —— 这就是 compound 效应。

        Batch-ingest all markdown/text files in a directory.

        参数说明：
            dir_path:  源文件目录路径
            recursive: True = 递归扫描子目录（默认），False = 只扫描顶层
            sort_by:   "name" = 按文件名排序（默认，这样 lv1 会在 lv2 前面），
                       "none" = 文件系统原生顺序

        返回值是一个 dict，字段：
            total, succeeded, failed, files_processed, errors

        Args:
            dir_path: Path to the directory containing source files.
            recursive: If True, scan subdirectories too (default).
            sort_by: How to order files — "name" (default) or "none".

        Returns:
            Dict with summary: {'total': N, 'succeeded': N, 'failed': N, ...}
        """
        # 收集所有符合条件的文件
        # Python 的元组 (".md", ".txt", ".markdown") 是不可变序列
        extensions = (".md", ".txt", ".markdown")
        files = []

        if recursive:
            # os.walk() 递归遍历目录树。每次迭代返回 (root, dirs, files)
            #   root  = 当前目录路径
            #   dirs  = 当前目录下的子目录名列表
            #   files = 当前目录下的文件名列表
            for root, dirs, dirnames in os.walk(dir_path):
                # dirs[:] = [...] 修改 dirs 列表会同时影响 os.walk 的行为
                # 我们跳过以 "." 开头的隐藏目录（如 .git）
                dirs[:] = [d for d in dirs if not d.startswith(".")]
                for fname in dirnames:
                    # .endswith() 可以接受元组参数，检查是否以其中任意一个结尾
                    if fname.endswith(extensions) and not fname.startswith("."):
                        files.append(os.path.join(root, fname))
        else:
            # os.listdir() = 列出目录下所有文件和子目录（不递归）
            for fname in os.listdir(dir_path):
                if fname.endswith(extensions) and not fname.startswith("."):
                    files.append(os.path.join(dir_path, fname))

        if not files:
            print(f"⚠  No markdown/text files found in {dir_path}")
            return {"total": 0, "succeeded": 0, "failed": 0,
                    "files_processed": [], "errors": []}

        # .sort() 对列表进行原地排序（直接修改列表，不返回新列表）
        if sort_by == "name":
            files.sort()

        print(f"\n📚 Batch Ingest: {len(files)} files found in {dir_path}")
        print("=" * 60)
        print(f"   Order: {'sorted by name' if sort_by == 'name' else 'filesystem order'}")
        print(f"   Each file builds on the wiki state from previous ones")
        print("=" * 60)

        succeeded = 0
        failed = 0
        errors = []

        # enumerate(files, 1) 同时返回索引和值，1 表示从 1 开始计数
        for i, filepath in enumerate(files, 1):
            # os.path.relpath() 把绝对路径转成相对于当前目录的路径（显示更友好）
            rel_path = os.path.relpath(filepath, os.getcwd())
            print(f"\n[{i}/{len(files)}] {rel_path}")

            try:
                # 调用单文件 ingest()，一个接一个处理
                if self.ingest(filepath):
                    succeeded += 1
                else:
                    failed += 1
                    errors.append(f"{rel_path}: ingest returned False")
            except KeyboardInterrupt:
                # 用户按了 Ctrl+C —— 优雅中断，不丢数据
                print(f"\n⏸  Batch interrupted by user at file {i}/{len(files)}")
                break
            except Exception as e:
                # 某个文件处理失败不应该中断整个批次
                failed += 1
                errors.append(f"{rel_path}: {e}")
                print(f"   ✗ Error: {e}")

        # ---- 打印批量处理的摘要 ----
        print("\n" + "=" * 60)
        print(f"📊 Batch complete: {succeeded} succeeded, {failed} failed "
              f"(out of {len(files)})")
        if errors:
            print(f"   Errors:")
            for err in errors[:10]:  # 最多显示前 10 条错误
                print(f"     - {err}")
            if len(errors) > 10:
                print(f"     ... and {len(errors) - 10} more")
        print(f"   Wiki now has {len(self.index.get_all_page_files())} pages")
        print("=" * 60)

        return {
            "total": len(files),
            "succeeded": succeeded,
            "failed": failed,
            "files_processed": files[:succeeded + failed],
            "errors": errors,
        }

    def query(self, question: str, save_answer: bool = False) -> Optional[str]:
        """
        回答一个问题 —— 搜索 wiki，让 LLM 综合答案。

        这是"探索的复利效应"的关键：一个好答案可以被保存为 wiki 页面，
        下次查询时就能引用它。

        Answer a question by searching and synthesizing across the wiki.

        Flow:
        1. 在 index 中搜索相关页面
        2. 读取这些页面的内容
        3. 让 LLM 综合出一个带引用的答案
        4. （可选）把答案保存为新的 wiki 页面

        Args:
            question:    要问的问题
            save_answer: True = LLM 建议保存时自动保存
                         False = 询问用户是否保存

        Returns:
            答案文本，失败时返回 None
        """
        print(f"\n🔍 Query: {question}")
        print("-" * 60)

        # Step 1: 在 index 中搜索相关页面
        matching_files = self.index.search(question)
        all_files = self.index.get_all_page_files()

        if not all_files:
            print("⚠  The wiki is empty. Ingest some sources first.")
            return None

        # Step 2: 读取相关页面（如果没有匹配的，读全部页面）
        # 对于小 wiki（< ~200 页），全读也没问题。
        # 🔧 当 wiki 更大时，加向量搜索来精确检索
        pages_to_read = matching_files if matching_files else all_files
        pages_content = self._read_wiki_pages(pages_to_read)

        print(f"   Searching {len(all_files)} pages, reading {len(pages_to_read)}")

        # Step 3: 让 LLM 综合答案
        print(f"   Calling {self.llm.model} to synthesize answer...")
        llm_result = self.llm.answer_query(
            question=question,
            wiki_pages=pages_content,
        )

        if not llm_result:
            print("✗ LLM call failed.")
            return None

        # Step 4: 解析并显示答案
        parsed = self._parse_query_result(llm_result)

        print("-" * 60)
        # .get("answer", llm_result) 的意思是：
        # 如果解析出了答案就用它，否则直接显示 LLM 原始输出
        print(parsed.get("answer", llm_result))

        # Step 5: 可选地保存答案为 wiki 页面
        # LLM 在其输出中会标注 SHOULD_SAVE: yes/no
        should_save = parsed.get("should_save", "no").lower() == "yes"
        if should_save:
            filename = parsed.get("suggested_filename", "query-result.md")
            category = parsed.get("suggested_category", "topic")

            if save_answer:
                self._save_query_as_page(llm_result, filename, category, question)
            else:
                print(f"\n💡 The LLM suggests saving this answer as a wiki page:")
                print(f"   File: {filename} (category: {category})")
                print(f"   To save it, re-run with --save or answer 'y':")
                # input() 等待用户输入，返回字符串。.strip() 去空白，.lower() 转小写
                response = input("   Save this answer? [y/N]: ").strip().lower()
                if response == "y":
                    self._save_query_as_page(llm_result, filename, category, question)

        # Step 6: 记录日志
        self.log.add_entry(
            operation="query",
            title=question[:80],  # 最多截取 80 个字符作为标题
            details=f"Sources used: {parsed.get('sources', 'N/A')}"[:500],
        )

        return parsed.get("answer", llm_result)

    def lint(self) -> Optional[str]:
        """
        对整个 wiki 做健康检查。

        LLM 会一次性读取所有 wiki 页面，然后：
          - 找出互相矛盾的论述
          - 标注可能过时的信息
          - 发现"孤立页面"（没有其他页面链接到它）
          - 发现"缺失页面"（重要概念被提到但没有独立页面）
          - 发现缺失的交叉引用
          - 指出知识盲区
          - 报告结构性问题

        建议定期运行（比如每摄入 10 个源文件后）。

        Health-check the entire wiki.

        The LLM reads ALL wiki pages and checks for contradictions,
        stale information, orphan pages, missing pages, missing
        cross-references, knowledge gaps, and structural issues.
        """
        print(f"\n🔬 Linting wiki...")
        print("-" * 60)

        # Step 1: 读取所有 wiki 页面
        all_files = self.index.get_all_page_files()
        if not all_files:
            print("⚠  The wiki is empty. Nothing to lint.")
            return None

        wiki_content = self._read_wiki_pages(all_files)
        wiki_index = self.index.read()

        print(f"   Reading {len(all_files)} pages ({len(wiki_content)} chars)")

        # 🔧 EXTENSION POINT: wiki 很大时，不要读全部页面。
        # 可以采样、或用两步法（先扫 index 找可疑页面，再深读）。

        # Step 2: 让 LLM 做检查
        print(f"   Calling {self.llm.model} to analyze...")
        llm_result = self.llm.lint_wiki(
            wiki_content=wiki_content,
            wiki_index=wiki_index,
        )

        if not llm_result:
            print("✗ LLM call failed.")
            return None

        # Step 3: 显示报告
        parsed = self._parse_lint_result(llm_result)

        print("-" * 60)
        # isinstance(obj, type) 检查 obj 是不是 type 类型的实例
        # 类比 C++: dynamic_cast 或 typeid 检查
        report = parsed if isinstance(parsed, str) else llm_result
        print(report)

        # Step 4: 记录日志
        issue_count = llm_result.count("### ")  # 粗略统计有几类问题
        self.log.add_entry(
            operation="lint",
            title=f"Wiki health check",
            details=f"Analyzed {len(all_files)} pages. Found issues in ~{issue_count} categories.",
        )

        return report

    # ==================================================================
    # 内部辅助方法 —— 文件 I/O（体力活部分）
    # INTERNAL HELPERS — File I/O
    # ==================================================================

    def _read_file(self, path: str) -> str:
        """
        安全地读取一个文件的内容。失败时返回空字符串而不是崩溃。

        Read a file, return its content or empty string on error.
        """
        try:
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            # 捕获所有异常并打印，但不会让程序崩溃
            print(f"⚠  Error reading {path}: {e}")
            return ""

    def _write_file(self, path: str, content: str) -> bool:
        """
        安全地将内容写入文件，自动创建所需目录。

        Write content to a file, creating directories as needed.
        """
        try:
            # os.makedirs 递归创建目录，exist_ok=True = 目录已存在也不报错
            # os.path.dirname 取路径的目录部分
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            return True
        except Exception as e:
            print(f"⚠  Error writing {path}: {e}")
            return False

    def _write_wiki_page(self, filename: str, content: str) -> Optional[str]:
        """
        将一个新的 wiki 页面写入 wiki/ 目录。

        做了几件安全处理：
          1. 用 os.path.basename() 去除文件名中的路径（防止路径穿越）
          2. 确保文件名以 .md 结尾
          3. 调用 _sanitize_page_content() 修复 LLM 常见的 frontmatter 格式错误

        Write a new wiki page to the wiki directory.

        Args:
            filename: 只需文件名（如 'entity-claude.md'），不含路径
            content:  页面的完整 markdown 内容

        Returns:
            成功返回文件名，失败返回 None
        """
        # 安全检查：basename 去掉任何路径前缀，防止 "../../etc/passwd" 这类攻击
        filename = os.path.basename(filename)
        if not filename.endswith(".md"):
            filename += ".md"

        # 修复 LLM 常见的 frontmatter 格式问题（缺少开头的 --- 等）
        content = self._sanitize_page_content(content)

        # 拼出完整路径
        filepath = os.path.join(self.wiki_dir, filename)
        if self._write_file(filepath, content):
            return filename
        return None

    def _sanitize_page_content(self, content: str) -> str:
        """
        在写入磁盘前，自动修复 LLM 常见的 frontmatter 格式错误。

        LLM 有时会犯两种错误：
          1. 忘记写开头的 ---（直接以 title: 开头）
          2. 把 YAML frontmatter 包在 ```yaml ... ``` 代码块里

        这个方法检测并自动修复这些问题，确保写到磁盘的都是标准格式。

        Auto-fix common LLM frontmatter mistakes before writing to disk.

        Fixes:
        1. Missing opening --- (LLM outputs "title:" directly without "---")
        2. Code-fenced YAML (```yaml ... ``` instead of bare --- ... ---)
        """
        # .lstrip() 去掉开头的空白字符（空格、换行、Tab）
        stripped = content.lstrip()

        # ---- 修复 1: 以 ```yaml 代码块开头的 ----
        if stripped.startswith("```yaml") or stripped.startswith("```yml"):
            # 找到代码块结束的位置
            fence_open_end = stripped.find("\n")
            if fence_open_end == -1:
                fence_open_end = len("```yaml")
            body_start = fence_open_end + 1

            # 找闭合的 ```
            fence_close = stripped.find("\n```", body_start)
            if fence_close == -1:
                fence_close = stripped.find("```", body_start)

            if fence_close != -1:
                # 提取两个 fence 之间的 YAML 内容
                yaml_part = stripped[body_start:fence_close].strip()
                # 去掉 LLM 可能在末尾加的多余 ---
                if yaml_part.endswith("---"):
                    yaml_part = yaml_part[:-3].strip()
                rest = stripped[fence_close:].lstrip()
                # 去掉结尾的 ```
                if rest.startswith("```"):
                    rest = rest[3:].lstrip()

                # 重组成标准的 --- ... --- 格式
                content = f"---\n{yaml_part}\n---\n\n{rest}"

        # ---- 修复 2: 没有以 --- 开头，但第一行是 key: value 格式 ----
        # 这意味着 LLM 忘记写开头的 --- 分隔符
        elif not stripped.startswith("---"):
            # .split("\n") 按行分割字符串
            first_line = stripped.split("\n")[0].strip()
            # 检查第一行是否像 YAML（包含冒号，不是标题）
            if ":" in first_line and not first_line.startswith("#"):
                # 寻找闭合的 ---（LLM 通常记得写它）
                lines = stripped.split("\n")
                closing_idx = None
                for i, line in enumerate(lines[:30]):  # 只在前 30 行找
                    if line.strip() == "---":
                        closing_idx = i
                        break
                if closing_idx is not None:
                    # 在开头插入缺失的 ---
                    content = "---\n" + stripped

        return content

    def _update_wiki_page(self, filename: str, new_section: str) -> Optional[str]:
        """
        向已有 wiki 页面追加新内容。

        当前实现是"直接追加到末尾"，用一个分隔线和注释标记这次更新。
        🔧 EXTENSION POINT: 更智能的合并 —— 插入到相关章节，而不是总是追加。
        可以让 LLM 决定新内容该放在哪里。

        Append new content to an existing wiki page.

        Args:
            filename:    要更新的 wiki 页面文件名
            new_section: 要追加的 markdown 内容

        Returns:
            成功返回文件名，失败返回 None
        """
        filename = os.path.basename(filename)
        filepath = os.path.join(self.wiki_dir, filename)

        if not os.path.exists(filepath):
            print(f"⚠  Cannot update {filename}: page doesn't exist. Creating new.")
            return self._write_wiki_page(filename, new_section)

        # 读已有内容
        existing = self._read_file(filepath)
        # 分隔线，标记这段是在 ingest 时添加的
        separator = "\n\n---\n*↑ Added during ingest*\n\n"
        # 拼接
        updated = existing + separator + new_section

        if self._write_file(filepath, updated):
            return filename
        return None

    def _read_wiki_pages(self, filenames: list[str]) -> str:
        """
        读取多个 wiki 页面并拼接在一起，每页之间用明确的分隔符。

        LLM 需要知道哪段内容来自哪个页面，所以我们用
        "=== PAGE: 文件名 ===" 做标记。

        Read multiple wiki pages and concatenate them with clear separators.

        Args:
            filenames: 文件名列表（也可能是带 [[link]] 格式的 index 搜索结果）

        Returns:
            拼接后的内容，带页面分隔标记
        """
        parts = []
        for fname in filenames:
            fname = fname.strip()

            # 如果 fname 是 "[[xxx.md]] — summary" 这种 index 搜索结果格式，
            # 用正则提取出纯文件名
            match = re.search(r'\[\[([^\]]+\.md)\]\]', fname)
            if match:
                fname = match.group(1)

            filepath = os.path.join(self.wiki_dir, fname)
            if os.path.exists(filepath):
                content = self._read_file(filepath)
                # 每个页面最多读 3000 字符（对 query/lint 够了，避免超 context 限制）
                if len(content) > 3000:
                    content = content[:3000] + "\n\n... [truncated]\n"
                parts.append(f"=== PAGE: {fname} ===\n{content}\n")
            else:
                parts.append(f"=== PAGE: {fname} ===\n[Page not found]\n")

        return "\n".join(parts)

    def _save_query_as_page(self, llm_result: str, filename: str,
                            category: str, question: str) -> None:
        """
        将查询结果保存为永久 wiki 页面。

        这是 llm-wiki.md 的一个关键洞察：好答案不应该消失在聊天历史中。
        它们应该成为 wiki 页面，让未来的查询能够引用。

        Save a query answer as a permanent wiki page.
        """
        filepath = self._write_wiki_page(filename, llm_result)
        if filepath:
            # 同时更新 index
            self.index.update(
                [{
                    "filename": filename,
                    "title": question[:60],
                    "category": category,
                    "summary": f"Query answer about: {question[:80]}",
                }],
                [],
            )
            print(f"   ✓ Saved answer as: {filename}")

    # ==================================================================
    # 内部辅助方法 —— 解析 LLM 输出（最难的部分！）
    # INTERNAL HELPERS — Parsing LLM output
    #
    # LLM 输出的是"半结构化文本"——既不是纯自然语言，也不是严格的 JSON。
    # 我们用正则表达式从中提取结构化数据。这是 AI 应用中最常见的模式。
    # ==================================================================

    def _parse_ingest_result(self, text: str) -> Optional[dict]:
        """
        解析 LLM 的 ingest 结构化输出。

        LLM 被要求按特定格式输出（见 llm_client.py 中的 prompt），
        比如 "---INGEST RESULT---" 标记包围、"### PAGE:" 标记每个新页面。
        这个函数用正则提取这些信息。

        返回值是一个 dict，包含：
          new_pages:     list of {filename, title, category, summary, content}
          updates:       list of {filename, content, new_summary}
          cross_refs:    str (交叉引用的描述文本)
          contradictions: str (矛盾标记的描述文本)

        Parse the LLM's structured ingest output.
        """
        result = {
            "new_pages": [],
            "updates": [],
            "cross_refs": "",
            "contradictions": "",
        }

        # 定位 ingest 结果块的起止标记
        start_marker = "---INGEST RESULT---"
        end_marker = "---END INGEST RESULT---"

        # str.find(sub) 返回 sub 的起始位置，找不到返回 -1
        start = text.find(start_marker)
        end = text.find(end_marker)

        if start == -1:
            # 如果 LLM 没有用标记包裹，就用整个文本作为 body
            body = text
        else:
            # 提取两个标记之间的内容
            # 注意：start + len(start_marker) = 跳过起始标记
            body = text[start + len(start_marker):end]

        # ---- 解析 "### PAGE:" 块（新页面） ----
        # 正则说明（给不熟悉正则的读者）：
        #   r'...'         原始字符串，反斜杠不需要转义
        #   ### PAGE: (.+?) 匹配 "### PAGE: " 后跟文件名，(.+?) 非贪婪捕获组
        #   \n             换行
        #   ### TITLE: (.+?)  匹配 "### TITLE: " 后跟标题
        #   ### CATEGORY: (.+?)  匹配 "### CATEGORY: " 后跟类别
        #   ---\n          匹配分隔线
        #   (.+?)          页面内容（非贪婪捕获）
        #   (?=...)        前瞻断言：后面必须跟着这些，但不消费
        #   re.DOTALL      让 . 也能匹配换行符
        page_pattern = (
            r'### PAGE: (.+?)\n'
            r'### TITLE: (.+?)\n'
            r'### CATEGORY: (.+?)\n'
            r'---\n'
            r'(.+?)'
            r'(?=\n### PAGE:|\n### UPDATE:|\n## Cross-References|\n## Contradictions|---END|$)'
        )
        for match in re.finditer(page_pattern, body, re.DOTALL):
            result["new_pages"].append({
                "filename": match.group(1).strip(),
                "title": match.group(2).strip(),
                "category": match.group(3).strip(),
                "content": match.group(4).strip(),
                # 从页面内容中提取一句话摘要
                "summary": self._extract_summary(match.group(4).strip()),
            })

        # ---- 备用解析：如果上面的正则没匹配到 ----
        # LLM 的输出格式可能不完全一致（这是 LLM 的固有问题），
        # 所以我们准备了一个更宽松的 fallback 解析器。
        if not result["new_pages"]:
            # 按 "### PAGE: " 分割
            page_blocks = re.split(r'\n### PAGE: ', body)
            for block in page_blocks[1:]:  # 跳过第一个（"### PAGE:" 之前的内容）
                lines = block.strip().split("\n")
                filename = lines[0].strip() if lines else "unknown.md"

                # 逐行扫描，找 CATEGORY、TITLE 和内容分隔符 ---
                category = "sources"
                title = filename
                content_start = 0
                for i, line in enumerate(lines):
                    if line.startswith("### CATEGORY:"):
                        category = line.replace("### CATEGORY:", "").strip()
                    elif line.startswith("### TITLE:"):
                        title = line.replace("### TITLE:", "").strip()
                    elif line.startswith("---"):
                        content_start = i + 1
                        break

                content = "\n".join(lines[content_start:]).strip()
                if content:
                    result["new_pages"].append({
                        "filename": filename,
                        "title": title,
                        "category": category,
                        "content": content,
                        "summary": self._extract_summary(content),
                    })

        # ---- 解析 "### UPDATE:" 块（页面更新） ----
        update_pattern = (
            r'### UPDATE: (.+?)\n'
            r'### CHANGE: (.+?)\n'
            r'---\n'
            r'(.+?)'
            r'(?=\n### UPDATE:|\n### PAGE:|\n## Cross-References|\n## Contradictions|---END|$)'
        )
        for match in re.finditer(update_pattern, body, re.DOTALL):
            result["updates"].append({
                "filename": match.group(1).strip(),
                "change_desc": match.group(2).strip(),
                "content": match.group(3).strip(),
            })

        # ---- 解析 Cross-References 区域 ----
        cross_refs_match = re.search(
            r'## Cross-References\n(.*?)(?=\n## Contradictions|---END|$)',
            body, re.DOTALL
        )
        if cross_refs_match:
            result["cross_refs"] = cross_refs_match.group(1).strip()

        # ---- 解析 Contradictions 区域 ----
        # s? 表示 s 可选：匹配 "Contradiction" 或 "Contradictions"
        contradictions_match = re.search(
            r'## Contradictions?\n(.*?)(?=\n## |---END|$)',
            body, re.DOTALL
        )
        if contradictions_match:
            result["contradictions"] = contradictions_match.group(1).strip()

        # 如果既没有新页面也没有更新，返回 None（解析失败）
        return result if (result["new_pages"] or result["updates"]) else None

    def _parse_query_result(self, text: str) -> dict:
        """
        解析 LLM 的 query 结构化输出。

        LLM 输出格式（见 prompt）：
          ## Answer\n...\n## Sources Used\n...\n## Confidence\n...

        我们返回一个 dict，如果没有解析到就用原始文本作为 answer。

        Parse the LLM's structured query output.
        """
        result = {
            "answer": text,        # 默认用整个响应作为答案
            "sources": "",
            "confidence": "unknown",
            "should_save": "no",
            "suggested_filename": "",
            "suggested_category": "topic",
        }

        # 用正则依次提取每个区域
        # re.search(pattern, text, re.DOTALL) 在全文搜索第一个匹配
        # (?=...) 是前瞻断言，匹配但不消费

        answer_match = re.search(
            r'## Answer\n(.*?)(?=\n## Sources Used|---END|$)',
            text, re.DOTALL
        )
        if answer_match:
            result["answer"] = answer_match.group(1).strip()

        sources_match = re.search(
            r'## Sources Used\n(.*?)(?=\n## Confidence|---END|$)',
            text, re.DOTALL
        )
        if sources_match:
            result["sources"] = sources_match.group(1).strip()

        conf_match = re.search(
            r'## Confidence\n(.*?)(?=\n## Suggested|---END|$)',
            text, re.DOTALL
        )
        if conf_match:
            result["confidence"] = conf_match.group(1).strip()

        # 提取保存建议
        save_match = re.search(
            r'### SHOULD_SAVE: (yes|no)',
            text, re.IGNORECASE  # re.IGNORECASE 忽略大小写
        )
        if save_match:
            result["should_save"] = save_match.group(1).lower()

        filename_match = re.search(
            r'### SUGGESTED_FILENAME: (.+)',
            text
        )
        if filename_match:
            result["suggested_filename"] = filename_match.group(1).strip()

        category_match = re.search(
            r'### SUGGESTED_CATEGORY: (.+)',
            text
        )
        if category_match:
            result["suggested_category"] = category_match.group(1).strip()

        return result

    def _parse_lint_result(self, text: str) -> str:
        """
        解析 LLM 的 lint 输出（基本就是提取标记之间的文本）。

        对于 lint，主要就是透传 LLM 生成的报告文本。
        🔧 EXTENSION POINT: 把报告解析成结构化数据（矛盾列表、孤儿页面列表等），
        这样可以在多次 lint 之间做 diff（"上次 lint 有 3 个矛盾，修了 2 个，还剩 1 个"）。

        Parse the LLM's structured lint output.
        """
        start_marker = "---LINT RESULT---"
        end_marker = "---END LINT RESULT---"

        start = text.find(start_marker)
        end = text.find(end_marker)

        if start != -1 and end != -1:
            return text[start + len(start_marker):end].strip()

        return text

    def _extract_summary(self, content: str) -> str:
        """
        从页面内容中提取一句话摘要。

        需要跳过的内容包括：
          1. YAML frontmatter（--- ... --- 之间的内容）
          2. 代码块中的 frontmatter（```yaml ... ```）
          3. 任何代码块（``` ... ```）
          4. 标题行（# 开头的行）

        找到的第一个实质性句子就是摘要。用一个简单的状态机实现。

        Extract a one-line summary from page content.
        """
        # 先过滤掉空行，然后每行去首尾空白
        lines = [l.strip() for l in content.split("\n") if l.strip()]
        if not lines:
            return "(no content)"

        # 状态机：两个布尔标志追踪"我们现在是否在 frontmatter/代码块内部"
        in_frontmatter = False
        in_code_fence = False

        for line in lines:
            # 处理标准 YAML frontmatter 的 --- 分隔符
            # 注意：代码块内的 --- 不算 frontmatter 的开始/结束
            if line == "---" and not in_code_fence:
                in_frontmatter = not in_frontmatter
                continue

            if in_frontmatter:
                continue

            # 处理代码块 ``` 或 ```yaml —— 切换 in_code_fence 状态
            if line.startswith("```"):
                in_code_fence = not in_code_fence
                continue

            if in_code_fence:
                continue

            # 跳过标题行
            if line.startswith("#"):
                continue

            # 找到了！第一句有实质内容的文本
            summary = line[:120]  # 截断到 120 字符
            if len(line) > 120:
                summary += "..."
            return summary

        # 什么都没找到？返回最后一行（作为 fallback）
        return lines[-1][:120] if lines else "(no content)"

    def _resolve_path(self, path: str) -> str:
        """
        把 config 中的路径（可能是相对路径）转成绝对路径。

        如果是相对路径（如 "raw"），就相对于 config 文件所在目录解析。
        如果是绝对路径（如 "/home/user/raw"），原样返回。

        Resolve a path from the config file: if relative, make it
        relative to the config file's directory.
        """
        if os.path.isabs(path):
            return path
        # os.path.normpath() 规范化路径：去掉多余的 // 和 ./ 等
        return os.path.normpath(os.path.join(self.config_dir, path))
