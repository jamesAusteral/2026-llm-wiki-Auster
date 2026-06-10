"""
Log Manager - Maintains the chronological operation log (wiki/log.md).

The log is an append-only record of everything that happens in the wiki:
ingests, queries, lint passes. Each entry has a parseable prefix so you
can grep for specific operations or recent activity.

Format of each entry:
    ## [2026-06-10 14:30:00] ingest | Article Title
    Details about what happened...

Usage:
    grep "^## \\[" wiki/log.md | tail -5    # Last 5 operations
    grep "ingest" wiki/log.md               # All ingest operations

Extension point: You could easily add log rotation, structured logging (JSON),
or export to other formats by modifying this module.
"""

import os
from datetime import datetime
from typing import Optional


class LogManager:
    """
    Manages the append-only operation log at wiki/log.md.

    The log serves two purposes:
    1. It gives you a timeline of wiki evolution — what was added when.
    2. It helps the LLM understand recent activity when making decisions.
    """

    def __init__(self, config: dict):
        """
        Args:
            config: Full config dict. We read config['paths']['log_file'].
        """
        self.log_path = config["paths"]["log_file"]
        log_config = config.get("log", {})
        # Template for log entry headers. Variables: {date}, {operation}, {title}
        self.entry_prefix = log_config.get(
            "entry_prefix",
            "## [{date}] {operation} | {title}"
        )

    def add_entry(self, operation: str, title: str,
                  details: Optional[str] = None) -> str:
        """
        Append a new entry to the log.

        Args:
            operation: Type of operation — "ingest", "query", or "lint".
            title: Short description (e.g., source filename, question text).
            details: Optional longer description of what happened.

        Returns:
            The formatted log entry text that was appended.
        """
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Build the header line using the configured prefix template
        header = self.entry_prefix.format(
            date=now,
            operation=operation,
            title=title,
        )

        # Build the full entry
        entry_parts = [header]
        if details:
            entry_parts.append(details)
        entry_parts.append("")  # blank line after entry
        entry_text = "\n".join(entry_parts)

        # Append to the log file
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(entry_text + "\n")

        return entry_text

    def get_recent_entries(self, count: int = 5) -> list[str]:
        """
        Get the most recent log entries (for the LLM to understand context).

        Args:
            count: Number of recent entries to return.

        Returns:
            List of entry strings, most recent last.
        """
        if not os.path.exists(self.log_path):
            return []

        with open(self.log_path, "r", encoding="utf-8") as f:
            content = f.read()

        # Split on the header pattern to get individual entries
        entries = []
        current_entry = []
        for line in content.split("\n"):
            if line.startswith("## ["):
                if current_entry:
                    entries.append("\n".join(current_entry))
                current_entry = [line]
            elif current_entry:
                current_entry.append(line)

        if current_entry:
            entries.append("\n".join(current_entry))

        # Return the last `count` entries (excluding the title line if present)
        # Filter out empty entries and the intro section
        entries = [e for e in entries if e.strip() and not e.startswith("# Wiki Log")]
        return entries[-count:] if len(entries) > count else entries
