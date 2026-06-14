"""
索引管理器（Index Manager）—— 维护 wiki/index.md 这个按类别组织的目录。
======================================================================

（中文说明）
index.md 是 wiki 的"地图"。当 LLM 需要回答问题时，先读 index 找到相关页面，
再深入阅读具体内容。在小到中等规模（~100个资料，~几百页）下，
这种方式避免了引入向量数据库等复杂基础设施。

index 按类别（category）组织：
  - Entities（实体） : 人、组织、地点等有名有姓的东西
  - Concepts（概念） : 思想、理论、框架、技术
  - Sources（源文件） : 原始资料的摘要页
  - Topics（主题）   : 跨实体和概念的综合概述
  - Comparisons（对比）: 由查询生成的对比分析

每种操作都会更新 index：ingest 添加新页面和更新已有页面的摘要，
lint 可能触发结构调整，query 可能将答案保存为新页面。

扩展点：
  - 添加基于关键词/模糊搜索的 search() 方法
  - 添加 Dataview 兼容的 YAML frontmatter（用于 Obsidian 集成）
  - 添加页面元数据（标签、日期、字数等）以支持更丰富的筛选

（English）
Index Manager - Maintains the content-oriented catalog (wiki/index.md).

The index is the map of the wiki. When the LLM needs to answer a query,
it reads the index first to find relevant pages, then drills into them.
This avoids the need for embedding-based RAG at small-to-medium scale.

The index is organized by category (entities, concepts, sources, topics,
comparisons) and lists every wiki page with a one-line summary.

Extension points:
- Add a search() method that does keyword/fuzzy search on the index.
- Add Dataview-compatible YAML frontmatter for Obsidian integration.
- Add page metadata (tags, dates, word count) for richer filtering.
"""

import os
import re  # Python 的正则表达式库，类比 C++ 的 <regex>
from datetime import datetime
from typing import Optional


class IndexManager:
    """
    管理 wiki/index.md —— wiki 中所有页面的目录。

    就像一个图书馆的卡片目录：你不需要翻遍每本书，先查目录就能找到
    相关的书架。index.md 就是 wiki 的卡片目录。

    Manages wiki/index.md — the catalog of all wiki pages.

    The index is structured as a markdown file with sections for each
    category. Each page is listed with a link and a one-line description.
    """

    def __init__(self, config: dict):
        """
        构造函数。从 config dict 中读取 index 文件路径和 wiki 类别配置。

        Args:
            config: 完整的配置字典（从 config.yaml 加载的）。
                    我们关心 config['paths']['index_file'] 和 config['wiki']
        """
        # index 文件在哪个路径（例如 "wiki/index.md"）
        self.index_path = config["paths"]["index_file"]

        # 获取 wiki 相关配置。config.get("wiki", {}) 的第二个参数 {} 是默认值：
        # 如果 config 中没有 "wiki" 这个 key，就用空字典 {}，避免报错。
        self.wiki_config = config.get("wiki", {})

        # 获取类别列表。self.wiki_config.get("categories", [...]) 的意思是：
        # 如果配置里没定义 categories，就用后面的默认列表
        self.categories = self.wiki_config.get("categories", [
            "entities", "concepts", "sources", "topics", "comparisons"
        ])

    # ==================================================================
    # 公开方法（Public API）
    # ==================================================================

    def read(self) -> str:
        """
        读取 index.md 的当前内容。

        Read the current index content.

        Returns:
            index.md 的完整文本，如果文件不存在返回空字符串 ""
            Full text of index.md, or empty string if it doesn't exist.
        """
        if not os.path.exists(self.index_path):
            return ""
        with open(self.index_path, "r", encoding="utf-8") as f:
            return f.read()

    def update(self, new_pages: list[dict], updated_pages: list[dict]) -> None:
        """
        在 ingest 操作后更新 index。

        这个方法由 engine 在 LLM 处理完源文件后调用。
        新页面被添加到对应的类别区域，已有页面的摘要得到更新。

        Update the index after an ingest operation.

        This is called by the engine after the LLM processes a source.
        New pages are added to the appropriate category sections.
        Updated pages have their summaries refreshed.

        Args:
            new_pages: 新页面列表。每个元素是一个 dict，包含：
                       'filename'（文件名）, 'title'（标题）,
                       'category'（类别）, 'summary'（一句话摘要）
            updated_pages: 已更新页面列表。每个元素是一个 dict，包含：
                           'filename'（文件名）,
                           'new_summary'（新摘要，可选）
        """
        content = self.read()
        if not content:
            # 如果 index 还不存在（比如第一次用），从头创建一个空的
            content = self._create_empty_index()

        # 处理新页面 —— 把它们加到对应类别的区域
        for page in new_pages:
            content = self._add_page_to_index(content, page)

        # 处理更新的页面 —— 刷新它们的一行摘要
        for page in updated_pages:
            if page.get("new_summary"):
                content = self._update_page_summary(
                    content, page["filename"], page["new_summary"]
                )

        # 更新页面总数和日期
        content = self._update_metadata(content)

        # 写回文件。os.makedirs 确保目录存在
        os.makedirs(os.path.dirname(self.index_path), exist_ok=True)
        with open(self.index_path, "w", encoding="utf-8") as f:
            f.write(content)

    def search(self, query: str) -> list[str]:
        """
        简单的关键词搜索（在 index 中搜，不是全文搜索）。

        这是故意保持简单的 —— 只是把 query 和每一行做大小写不敏感的匹配。
        对于更高级的搜索，可以集成 qmd (https://github.com/tobi/qmd)
        或添加 BM25/TF-IDF 评分。

        Simple keyword search over the index.

        This is intentionally basic — just splits the query into words
        and returns lines that match. For a more sophisticated search,
        you could integrate qmd (https://github.com/tobi/qmd) or add
        BM25/TF-IDF scoring.

        Args:
            query: 搜索关键词。Search query string.

        Returns:
            包含关键词的 index 行列表。List of matching lines from the index.
        """
        content = self.read()
        if not content:
            return []

        # .lower() 转小写，实现大小写不敏感的搜索
        query_lower = query.lower()
        results = []

        # content.split("\n") 按换行符分割成多行，逐行检查
        # 类比 C++: std::stringstream + std::getline
        for line in content.split("\n"):
            if query_lower in line.lower():
                results.append(line.strip())  # .strip() 去掉首尾空白

        return results

    def get_all_page_files(self) -> list[str]:
        """
        从 index 中提取所有 wiki 页面的文件名。

        这个方法用正则表达式从 index 文本中找出所有 markdown 链接。
        支持两种格式：
          - [[filename.md]]       （Obsidian/wiki 风格的双括号链接）
          - [title](filename.md)  （标准 markdown 链接）

        Extract all wiki page filenames from the index.

        Returns:
            文件名列表，如 ['entity-llm.md', 'concept-rag.md', ...]
        """
        content = self.read()
        # 用 set() 去重。set 是 Python 的集合类型，自动去除重复元素
        # 类比 C++: std::unordered_set<string>
        files = set()

        # re.finditer(pattern, text) 在文本中查找所有匹配 pattern 的位置
        # 返回一个迭代器，每次迭代给出一个 match 对象
        # r'...' 是 Python 的"原始字符串"，反斜杠不需要转义，适合写正则

        # 匹配 [[文件名.md]] 格式
        # \[\[  → 匹配两个左方括号（[ 在正则里是特殊字符，所以用 \ 转义）
        # ([^\]]+\.md)  → 捕获组：一个或多个非右方括号字符 + ".md"
        # \]\]  → 匹配两个右方括号
        for match in re.finditer(r'\[\[([^\]]+\.md)\]\]', content):
            files.add(match.group(1))  # group(1) = 第一个捕获组的内容 = 文件名

        # 匹配 [标题](文件名.md) 格式
        for match in re.finditer(r'\[([^\]]+)\]\(([^)]+\.md)\)', content):
            files.add(match.group(2))  # group(2) = 第二个捕获组 = 文件名

        # sorted() 返回排序后的列表。set 本身是无序的，sorted 后变成有序 list
        return sorted(files)

    # ==================================================================
    # 内部辅助方法（Internal helpers）
    # 以下划线开头的名字在 Python 中约定表示"私有方法"，外部不应该调用。
    # 类似于 C++ 中放在 private: 区域。
    # ==================================================================

    def _create_empty_index(self) -> str:
        """
        生成一个全新的空 index.md 模板。

        Generate a fresh index.md template.
        """
        # Python 的 list 拼接字符串模式：
        # 先创建一个空 list，然后 .append() 逐段添加，最后 "\n".join() 拼起来
        # 这比循环中反复 += 拼接字符串更高效（Python 字符串不可变，+= 会创建新对象）
        sections = []
        sections.append("# Wiki Index\n")
        sections.append(
            "This is the catalog of all pages in this wiki. "
            "It's organized by category.\n"
        )
        sections.append("The LLM updates this file whenever pages are added, "
                        "removed, or changed.\n")
        # f-string（格式化字符串）: f"...{变量}..." 是 Python 3.6+ 的语法
        # 把 {} 里的表达式求值并嵌入字符串。类比 C++: std::format("...{}...", var)
        sections.append(f"**Total pages: 0** | "
                        f"**Last updated: {datetime.now().strftime('%Y-%m-%d')}**\n")
        sections.append("\n---\n")

        # 每个类别的描述文字
        category_descriptions = {
            "entities": "People, organizations, places, things — named things that exist in the world.",
            "concepts": "Ideas, theories, frameworks, techniques — abstract things you think about.",
            "sources": "Summaries of ingested source documents.",
            "topics": "Broader overviews that synthesize across entities and concepts.",
            "comparisons": "Side-by-side analysis generated from queries.",
        }

        for cat in self.categories:
            # dict.get(key, default) 安全取值，找不到就返回默认
            desc = category_descriptions.get(cat, f"Pages about {cat}.")
            sections.append(f"\n## {cat.capitalize()}\n")     # capitalize() 首字母大写
            sections.append(f"> {desc}\n\n")
            sections.append(f"*(No {cat} pages yet)*\n")

        return "\n".join(sections)

    def _add_page_to_index(self, content: str, page: dict) -> str:
        """
        向 index 的某个类别区域添加一个新页面条目。

        条目的格式是：
            - [[filename.md]] — 一句话摘要

        Add a new page entry to the appropriate category section.

        The entry format is:
            - [[filename.md]] — One-line summary
        """
        # 取出 category，转小写。如果 page 里没 category，默认 "sources"
        category = page.get("category", "sources").lower()

        # 类别名标准化：LLM 常输出单数（"concept"），而 config 用复数（"concepts"）。
        # 做一个单数→复数的映射表，有问题就 fallback 到原来的值。
        # Normalize: LLMs often output singular ("concept") while config uses
        # plural ("concepts"). Map both to the config-expected plural form.
        singular_to_plural = {
            "entity": "entities", "entities": "entities",
            "concept": "concepts", "concepts": "concepts",
            "source": "sources", "sources": "sources",
            "topic": "topics", "topics": "topics",
            "comparison": "comparisons", "comparisons": "comparisons",
        }
        category = singular_to_plural.get(category, category)

        # 如果标准化后的类别不在我们支持的类别列表中，使用默认的 "sources"
        if category not in self.categories:
            category = "sources"  # Default fallback

        filename = page["filename"]
        title = page.get("title", filename)
        summary = page.get("summary", "")

        # 构建条目行，f-string 把变量嵌入字符串
        entry = f"- [[{filename}]] — {summary}\n"

        # 在 index 中找到对应类别区域。
        # capitalize() 将首字母大写（"sources" → "Sources"），匹配 "## Sources" 标题
        section_header = f"## {category.capitalize()}"

        # str.find(sub) 返回 sub 第一次出现的位置，找不到返回 -1
        # 类比 C++ 的 string::find()
        section_pos = content.find(section_header)
        if section_pos == -1:
            # 类别区域还不存在 —— 追加到 index 末尾
            return content + f"\n## {category.capitalize()}\n\n{entry}\n"

        # 找到类别标题后面的第一个换行，从那之后开始找
        after_header = content.find("\n", section_pos) + 1

        # 检查是否还有占位符 "(No XXX pages yet)"
        placeholder = f"*(No {category} pages yet)*"
        placeholder_pos = content.find(placeholder, after_header)

        if placeholder_pos != -1:
            # 还有占位符 → 用第一条真实条目替换占位符
            # str.replace(old, new, count) 中 count=1 表示只替换第一次出现
            content = content.replace(placeholder, entry.rstrip(), 1)
        else:
            # 没有占位符 → 在类别描述行后面插入新条目
            # 找到类别标题后的第一个空行（"\n\n"），在那之后插入
            insert_pos = content.find("\n\n", after_header)
            if insert_pos != -1:
                # Python 字符串切片: content[:A] 是 [0, A)，content[A:] 是 [A, end)
                # 把内容分成"插入点之前" + "新条目" + "插入点之后"
                content = (content[:insert_pos + 2] +
                          entry + content[insert_pos + 2:])
            else:
                # 找不到空行？直接追加到末尾（fallback）
                content = content + entry

        return content

    def _update_page_summary(self, content: str, filename: str,
                             new_summary: str) -> str:
        """
        更新 index 中某个已有页面的一行摘要。

        Update the one-line summary for an existing page in the index.
        """
        # 构造要查找的模式: "- [[文件名]] — "
        pattern = f"- [[{filename}]] — "
        pos = content.find(pattern)
        if pos == -1:
            # 没找到这个页面（可能 index 被手动编辑过），放弃更新
            return content

        # 找到这行的结尾（下一个换行符）
        line_end = content.find("\n", pos)
        if line_end == -1:
            line_end = len(content)

        # 构建新行，替换旧行
        new_line = f"- [[{filename}]] — {new_summary}"
        # content[:pos] = 行之前的部分
        # content[line_end:] = 行之后的部分
        content = content[:pos] + new_line + content[line_end:]

        return content

    def _update_metadata(self, content: str) -> str:
        """
        更新 index 顶部的元数据行：总页面数和最后更新日期。

        Update the total page count and last-updated date.
        """
        all_pages = self.get_all_page_files()
        total = len(all_pages)  # len() 取 list/set 的元素个数，类比 C++ 的 .size()
        today = datetime.now().strftime("%Y-%m-%d")

        # 构建元数据行
        meta_line = f"**Total pages: {total}** | **Last updated: {today}**"

        # 如果 index 中已经有元数据行，就替换它
        # re.sub(pattern, replacement, text) = 正则替换
        # r'\*\*Total pages: \d+\*\* \| \*\*Last updated: [^*]+\*\*'
        #   \*\* → 匹配 **（正则中 * 是特殊字符，需转义）
        #   \d+  → 匹配一个或多个数字
        #   [^*]+ → 匹配一个或多个非 * 字符
        if "**Total pages:" in content:
            content = re.sub(
                r'\*\*Total pages: \d+\*\* \| \*\*Last updated: [^*]+\*\*',
                meta_line,
                content
            )
        else:
            # 还没有元数据行 → 在标题后面插入一行
            first_heading_end = content.find("\n", content.find("# Wiki Index"))
            # 找到 "# Wiki Index" 标题所在行的末尾，在它后面插入元数据行
            content = (content[:first_heading_end + 1] + "\n" +
                      meta_line + "\n" + content[first_heading_end + 1:])

        return content
