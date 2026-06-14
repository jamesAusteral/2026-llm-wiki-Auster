"""
日志管理器（Log Manager）—— 维护 wiki/log.md 这个按时间排列的操作记录。
====================================================================

（中文说明）
log.md 是一个"只追加不修改"的流水账，记录 wiki 中发生的一切：
ingest（摄入了什么）、query（查询了什么）、lint（检查结果）。

每条记录的格式：
    ## [2026-06-10 14:30:00] ingest | 文件名
    详细信息...

这样设计的好处：
  1. 你可以用 grep 快速查找：grep "^## \\\\[" wiki/log.md | tail -5  # 最近5条
  2. LLM 在操作时可以看最近的 log，了解"最近发生了什么"，做出更好的决策

扩展点：将来可以加日志轮转、结构化日志（JSON格式）、导出等功能。

（English）
Log Manager - Maintains the chronological operation log (wiki/log.md).

The log is an append-only record of everything that happens in the wiki:
ingests, queries, lint passes. Each entry has a parseable prefix so you
can grep for specific operations or recent activity.

Format of each entry:
    ## [2026-06-10 14:30:00] ingest | Article Title
    Details about what happened...

Usage:
    grep "^## \\\\[" wiki/log.md | tail -5    # Last 5 operations
    grep "ingest" wiki/log.md               # All ingest operations

Extension point: You could easily add log rotation, structured logging (JSON),
or export to other formats by modifying this module.
"""

import os
from datetime import datetime
from typing import Optional  # Python 的类型注解：Optional[str] 等价于 C++ 的 std::optional<string>


class LogManager:
    """
    管理 wiki/log.md —— 一个只追加的时间线记录。

    类比 C++ 的话，这就是一个专门操作日志文件的类，提供两个方法：
      - add_entry():  追加一条新记录（类似 fprintf(logfile, ...)）
      - get_recent_entries(): 读取最近 N 条记录

    Manages the append-only operation log at wiki/log.md.

    The log serves two purposes:
    1. It gives you a timeline of wiki evolution — what was added when.
    2. It helps the LLM understand recent activity when making decisions.
    """

    def __init__(self, config: dict):
        """
        构造函数。Python 的 __init__ 就是 C++ 的构造函数。
        self 就是 C++ 的 this 指针（Python 必须显式写出来）。

        config 参数的类型是 dict —— Python 字典，类比 C++ 的 std::map<string, any>。
        从 config.yaml 解析出来就是一个嵌套的 dict。

        Args:
            config: 完整的配置字典。我们读 config['paths']['log_file'] 来知道 log 文件在哪。
        """
        # 从 config dict 中取 log 文件路径。config["paths"] 返回一个 dict，
        # 再 ["log_file"] 取值。如果 key 不存在会抛异常（不像 C++ map 返回默认值）。
        self.log_path = config["paths"]["log_file"]

        # dict.get(key, default) 是安全取值：如果 key 不存在，返回 default。
        # 这里的 {} 是空 dict，作为默认值。类比：config.get("log", {}) = "如果没配 log 段就用空 map"
        log_config = config.get("log", {})

        # 日志条目标题的模板。{date} {operation} {title} 是占位符，
        # 后面用 .format() 替换。类比 C++ 的 std::format 或 sprintf。
        # Template for log entry headers. Variables: {date}, {operation}, {title}
        self.entry_prefix = log_config.get(
            "entry_prefix",
            "## [{date}] {operation} | {title}"
        )

    def add_entry(self, operation: str, title: str,
                  details: Optional[str] = None) -> str:
        """
        向 log.md 追加一条新记录。

        Python 参数语法说明：
          operation: str           ← 类型注解，表示这是字符串参数
          details: Optional[str] = None  ← Optional[str] 表示可以是 str 或 None
                                          = None 是默认值，相当于 C++ 的默认参数

        Append a new entry to the log.

        Args:
            operation: 操作类型 — "ingest"、"query" 或 "lint"
                       Type of operation — "ingest", "query", or "lint".
            title:     简短描述（例如源文件名、问题内容等）
                       Short description (e.g., source filename, question text).
            details:   可选，更长的详细描述
                       Optional longer description of what happened.

        Returns:
            The formatted log entry text that was appended.
        """
        # datetime.now() 获取当前时间，strftime 格式化输出
        # 类比 C++ 的 std::chrono::system_clock::now() + strftime()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Python 字符串的 .format() 方法：将 {} 占位符替换为参数值。
        # 这行把 {date} {operation} {title} 替换成实际的时间、操作类型、标题。
        # 类比 C++: std::format("## [{}] {} | {}", date, op, title)
        header = self.entry_prefix.format(
            date=now,
            operation=operation,
            title=title,
        )

        # 拼装完整条目。Python 的 list 用 [] 创建，类似 C++ 的 std::vector。
        # entry_parts = [header] 创建一个包含一个元素的列表。
        # Build the full entry
        entry_parts = [header]
        if details:
            entry_parts.append(details)  # .append() = push_back()
        entry_parts.append("")  # 条目末尾加一个空行（让 log 文件可读性更好）
        # "\n".join(list) 用换行符连接列表中的所有字符串
        # 类比 C++: 手动循环 + string += "\n" + item
        entry_text = "\n".join(entry_parts)

        # os.makedirs() 递归创建目录，exist_ok=True 表示目录已存在也不报错
        # 类比 C++: std::filesystem::create_directories()
        # os.path.dirname() 取路径的目录部分，如 "wiki/log.md" → "wiki"
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)

        # with open() as f: 是 Python 的 RAII 模式
        # "a" = append 模式（追加写入），encoding="utf-8" 指定编码
        # with 块结束时自动关闭文件，即使发生异常也会关。类比 C++ 的 ifstream + 析构函数
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(entry_text + "\n")

        return entry_text

    def get_recent_entries(self, count: int = 5) -> list[str]:
        """
        获取最近 N 条日志记录（供 LLM 了解上下文）。

        Get the most recent log entries (for the LLM to understand context).

        Args:
            count: 要返回的最近记录数量。Number of recent entries to return.

        Returns:
            记录字符串的列表，最近的排在最后。
            List of entry strings, most recent last.
        """
        # 如果 log 文件还不存在，返回空列表
        if not os.path.exists(self.log_path):
            return []

        # "r" = read 模式。f.read() 读入整个文件内容，返回一个字符串。
        with open(self.log_path, "r", encoding="utf-8") as f:
            content = f.read()

        # 按 "## [" 这个头部模式分割，得到每条独立的记录。
        # .split("\n") 把整个文件按行分割成 list[str]
        # 然后逐行扫描：遇到 "## [" 开头的行 = 新记录的起点
        entries = []
        current_entry = []

        for line in content.split("\n"):
            if line.startswith("## ["):
                # 遇到新记录头：先把当前收集的旧记录存起来（如果有的话）
                if current_entry:
                    entries.append("\n".join(current_entry))
                # 开始收集新记录
                current_entry = [line]
            elif current_entry:
                # 不是头部行，追加到当前记录中
                current_entry.append(line)

        # 别忘了最后一条记录
        if current_entry:
            entries.append("\n".join(current_entry))

        # Python 列表推导式（list comprehension）:
        # [e for e in entries if condition]
        # 意思是：遍历 entries，把满足 condition 的元素 e 放入新列表
        # 这里过滤掉空记录和文件标题行（"# Wiki Log"）
        entries = [e for e in entries if e.strip() and not e.startswith("# Wiki Log")]

        # Python 切片（slice）: entries[-count:] 表示"从倒数第 count 个到末尾"
        # 如果 entries 不够 count 个，切片不会报错，只会返回实际存在的元素
        # 类比 Python 没有 C++ vector 的越界问题
        return entries[-count:] if len(entries) > count else entries
