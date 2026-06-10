"""
Wiki Engine - The core orchestrator for all wiki operations.

This is the main class that ties everything together. It coordinates:
- LLMClient:    Calls Claude to do the thinking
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
finding connections, writing prose). This separation makes the system
easy to understand and modify.

Extension points (marked with "🔧 EXTENSION POINT" in comments):
- Add new operations (e.g., "compare" to diff two pages)
- Add output formats (slides, charts, etc.)
- Add web search during ingest for enrichment
- Add a review/approval step before writing pages
- Add batch ingest for processing many sources at once
"""

import os
import re
import yaml
from pathlib import Path
from typing import Optional

from .llm_client import LLMClient
from .indexer import IndexManager
from .logger import LogManager


class WikiEngine:
    """
    The main wiki engine. Create one instance and use its three main methods.

    Usage:
        engine = WikiEngine("config.yaml")
        engine.ingest("raw/my-article.md")
        answer = engine.query("What is the main argument?")
        issues = engine.lint()
    """

    def __init__(self, config_path: str = "config.yaml"):
        """
        Initialize the wiki engine.

        Args:
            config_path: Path to the YAML configuration file.

        The config file controls everything: paths, LLM settings, wiki
        structure conventions. See config.yaml for documentation of each
        setting.
        """
        # Load configuration
        with open(config_path, "r", encoding="utf-8") as f:
            self.config = yaml.safe_load(f)

        # Store the config directory so relative paths resolve correctly
        self.config_dir = os.path.dirname(os.path.abspath(config_path))

        # Resolve paths relative to config file location
        paths = self.config.get("paths", {})
        self.raw_dir = self._resolve_path(paths.get("raw_dir", "raw"))
        self.wiki_dir = self._resolve_path(paths.get("wiki_dir", "wiki"))

        # Initialize sub-components
        self.llm = LLMClient(self.config)
        self.index = IndexManager(self.config)
        self.log = LogManager(self.config)

    # ==================================================================
    # PUBLIC API — The three main operations
    # ==================================================================

    def ingest(self, source_path: str) -> bool:
        """
        Process a new source document and integrate it into the wiki.

        This is the core workflow described in llm-wiki.md:
        1. Read the source document
        2. Send it to the LLM with the current wiki index
        3. Parse the LLM's structured output
        4. Create new wiki pages and update existing ones
        5. Update the index and log

        Args:
            source_path: Path to the source file (relative to CWD or absolute).

        Returns:
            True if ingestion succeeded, False otherwise.
        """
        print(f"\n📥 Ingesting: {source_path}")
        print("-" * 60)

        # Step 1: Read the source document
        if not os.path.exists(source_path):
            print(f"✗ Source file not found: {source_path}")
            return False

        source_content = self._read_file(source_path)
        if not source_content:
            print(f"✗ Source file is empty: {source_path}")
            return False

        source_name = os.path.basename(source_path)
        print(f"   Read {len(source_content)} characters from {source_name}")

        # Step 2: Get current wiki index (so LLM knows what exists)
        wiki_index = self.index.read()
        print(f"   Current wiki has {len(self.index.get_all_page_files())} pages")

        # Step 3: Ask the LLM to process the source
        print(f"   Calling {self.llm.model} to analyze the source...")
        llm_result = self.llm.ingest_source(
            source_path=source_name,
            source_content=source_content,
            wiki_index=wiki_index,
        )

        if not llm_result:
            print("✗ LLM call failed. Ingest aborted.")
            return False

        # Step 4: Parse the LLM's structured output
        parsed = self._parse_ingest_result(llm_result)
        if not parsed:
            print("✗ Failed to parse LLM output. Raw output saved for debugging.")
            # Save the raw output so the user can inspect it
            debug_path = os.path.join(self.wiki_dir, "_ingest_debug.txt")
            self._write_file(debug_path, llm_result)
            print(f"   Debug output saved to: {debug_path}")
            return False

        # Step 5: Create new wiki pages
        created_files = []
        for page in parsed.get("new_pages", []):
            filepath = self._write_wiki_page(
                page["filename"], page["content"]
            )
            if filepath:
                created_files.append(filepath)
                print(f"   ✓ Created: {page['filename']}")

        # Step 6: Update existing wiki pages
        updated_files = []
        for update in parsed.get("updates", []):
            filename = update.get("filename")
            new_content = update.get("content", "")
            if filename and new_content:
                filepath = self._update_wiki_page(filename, new_content)
                if filepath:
                    updated_files.append(filepath)
                    print(f"   ✓ Updated: {filename}")

        # Step 7: Update the index
        index_updates = []
        for page in parsed.get("new_pages", []):
            index_updates.append({
                "filename": page["filename"],
                "title": page.get("title", page["filename"]),
                "category": page.get("category", "sources"),
                "summary": page.get("summary", ""),
            })

        # Collect updated page summaries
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

        # Step 8: Append to the log
        details = []
        if created_files:
            details.append(f"Created: {', '.join(created_files)}")
        if updated_files:
            details.append(f"Updated: {', '.join(updated_files)}")
        if parsed.get("cross_refs"):
            details.append(f"Cross-refs: {len(parsed['cross_refs'])} new links")
        if parsed.get("contradictions"):
            c = parsed["contradictions"]
            if c != "None found." and c != "None found":
                details.append(f"Contradictions flagged: {c[:200]}")

        self.log.add_entry(
            operation="ingest",
            title=source_name,
            details="\n".join(details) if details else None,
        )

        # Step 9: Summary
        print("-" * 60)
        print(f"✅ Ingest complete!")
        print(f"   Created {len(created_files)} pages, updated {len(updated_files)} pages")
        if parsed.get("cross_refs"):
            print(f"   Found {len(parsed['cross_refs'])} new cross-references")
        if parsed.get("contradictions"):
            print(f"   Contradictions: {parsed['contradictions'][:200]}")

        return True

    def query(self, question: str, save_answer: bool = False) -> Optional[str]:
        """
        Answer a question by searching and synthesizing across the wiki.

        Flow:
        1. Search the index for relevant pages
        2. Read those pages
        3. Ask the LLM to synthesize an answer
        4. Optionally save the answer as a new wiki page

        This is how your explorations compound — a good answer becomes a
        permanent wiki page that future queries can draw on.

        Args:
            question: The question to answer.
            save_answer: If True, automatically save the answer as a wiki page
                         if the LLM recommends it. If False, ask the user.

        Returns:
            The answer text, or None if something went wrong.
        """
        print(f"\n🔍 Query: {question}")
        print("-" * 60)

        # Step 1: Search the index for relevant pages
        matching_files = self.index.search(question)
        all_files = self.index.get_all_page_files()

        if not all_files:
            print("⚠  The wiki is empty. Ingest some sources first.")
            return None

        # Step 2: Read matching pages (or all pages if none match).
        # For a small wiki, reading everything is fine. For larger wikis,
        # you'd want smarter retrieval (🔧 EXTENSION POINT: add vector search).
        pages_to_read = matching_files if matching_files else all_files
        pages_content = self._read_wiki_pages(pages_to_read)

        print(f"   Searching {len(all_files)} pages, reading {len(pages_to_read)}")

        # Step 3: Ask the LLM to answer
        print(f"   Calling {self.llm.model} to synthesize answer...")
        llm_result = self.llm.answer_query(
            question=question,
            wiki_pages=pages_content,
        )

        if not llm_result:
            print("✗ LLM call failed.")
            return None

        # Step 4: Parse and display the answer
        parsed = self._parse_query_result(llm_result)

        print("-" * 60)
        print(parsed.get("answer", llm_result))

        # Step 5: Optionally save as wiki page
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
                response = input("   Save this answer? [y/N]: ").strip().lower()
                if response == "y":
                    self._save_query_as_page(llm_result, filename, category, question)

        # Step 6: Log
        self.log.add_entry(
            operation="query",
            title=question[:80],
            details=f"Sources used: {parsed.get('sources', 'N/A')}"[:500],
        )

        return parsed.get("answer", llm_result)

    def lint(self) -> Optional[str]:
        """
        Health-check the entire wiki.

        The LLM reads ALL wiki pages and checks for:
        - Contradictions between pages
        - Stale information
        - Orphan pages (no incoming links)
        - Missing pages (important concepts without their own page)
        - Missing cross-references
        - Knowledge gaps
        - Structural issues

        This keeps the wiki healthy as it grows. Run it periodically.
        """
        print(f"\n🔬 Linting wiki...")
        print("-" * 60)

        # Step 1: Read all wiki pages
        all_files = self.index.get_all_page_files()
        if not all_files:
            print("⚠  The wiki is empty. Nothing to lint.")
            return None

        wiki_content = self._read_wiki_pages(all_files)
        wiki_index = self.index.read()

        print(f"   Reading {len(all_files)} pages ({len(wiki_content)} chars)")

        # 🔧 EXTENSION POINT: For large wikis, instead of reading everything,
        # sample pages or use a two-pass approach (index first, then deep-dive).

        # Step 2: Ask the LLM to lint
        print(f"   Calling {self.llm.model} to analyze...")
        llm_result = self.llm.lint_wiki(
            wiki_content=wiki_content,
            wiki_index=wiki_index,
        )

        if not llm_result:
            print("✗ LLM call failed.")
            return None

        # Step 3: Display the report
        parsed = self._parse_lint_result(llm_result)

        print("-" * 60)
        report = parsed if isinstance(parsed, str) else llm_result
        print(report)

        # Step 4: Log
        # Count how many issues were found
        issue_count = llm_result.count("### ")
        self.log.add_entry(
            operation="lint",
            title=f"Wiki health check",
            details=f"Analyzed {len(all_files)} pages. Found issues in ~{issue_count} categories.",
        )

        return report

    # ==================================================================
    # INTERNAL HELPERS — File I/O
    # ==================================================================

    def _read_file(self, path: str) -> str:
        """Read a file, return its content or empty string."""
        try:
            with open(path, "r", encoding="utf-8") as f:
                return f.read()
        except Exception as e:
            print(f"⚠  Error reading {path}: {e}")
            return ""

    def _write_file(self, path: str, content: str) -> bool:
        """Write content to a file, creating directories as needed."""
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            return True
        except Exception as e:
            print(f"⚠  Error writing {path}: {e}")
            return False

    def _write_wiki_page(self, filename: str, content: str) -> Optional[str]:
        """
        Write a new wiki page to the wiki directory.

        Args:
            filename: Just the filename (e.g., 'entity-claude.md').
            content: Full markdown content for the page.

        Returns:
            The relative path of the created file, or None on error.
        """
        # Sanitize filename: remove path traversal, ensure it ends in .md
        filename = os.path.basename(filename)
        if not filename.endswith(".md"):
            filename += ".md"

        filepath = os.path.join(self.wiki_dir, filename)
        if self._write_file(filepath, content):
            return filename
        return None

    def _update_wiki_page(self, filename: str, new_section: str) -> Optional[str]:
        """
        Append or insert content into an existing wiki page.

        For simplicity, new content is appended to the end of the page
        with a header indicating it was added by an ingest operation.

        🔧 EXTENSION POINT: Smarter merging — insert into relevant sections
        rather than always appending. Could use the LLM to decide where
        to place new content within the page.

        Args:
            filename: The wiki page to update.
            new_section: Content to add (in markdown).

        Returns:
            The filename if successful, None on error.
        """
        filename = os.path.basename(filename)
        filepath = os.path.join(self.wiki_dir, filename)

        if not os.path.exists(filepath):
            print(f"⚠  Cannot update {filename}: page doesn't exist. Creating new.")
            return self._write_wiki_page(filename, new_section)

        # Append new content with a separator
        existing = self._read_file(filepath)
        separator = "\n\n---\n*↑ Added during ingest*\n\n"
        updated = existing + separator + new_section

        if self._write_file(filepath, updated):
            return filename
        return None

    def _read_wiki_pages(self, filenames: list[str]) -> str:
        """
        Read multiple wiki pages and concatenate them with clear separators.

        The format makes it easy for the LLM to know which content comes
        from which page.

        Args:
            filenames: List of filenames (or index search result lines).

        Returns:
            Concatenated content with page markers.
        """
        parts = []
        for fname in filenames:
            # Clean up: filenames might be full lines from index search
            fname = fname.strip()
            # Extract filename from [[link]] format if needed
            match = re.search(r'\[\[([^\]]+\.md)\]\]', fname)
            if match:
                fname = match.group(1)

            filepath = os.path.join(self.wiki_dir, fname)
            if os.path.exists(filepath):
                content = self._read_file(filepath)
                # Truncate very long pages for query/lint context
                # 🔧 EXTENSION POINT: smarter truncation or chunking
                if len(content) > 3000:
                    content = content[:3000] + "\n\n... [truncated]\n"
                parts.append(f"=== PAGE: {fname} ===\n{content}\n")
            else:
                parts.append(f"=== PAGE: {fname} ===\n[Page not found]\n")

        return "\n".join(parts)

    def _save_query_as_page(self, llm_result: str, filename: str,
                            category: str, question: str) -> None:
        """
        Save a query answer as a permanent wiki page.

        This is a key insight from llm-wiki.md: good answers shouldn't
        disappear into chat history. They should become wiki pages that
        future queries can draw on.
        """
        filepath = self._write_wiki_page(filename, llm_result)
        if filepath:
            # Update index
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
    # INTERNAL HELPERS — Parsing LLM output
    # ==================================================================

    def _parse_ingest_result(self, text: str) -> Optional[dict]:
        """
        Parse the LLM's structured ingest output.

        The LLM is instructed to output in a specific format with markers
        like '---INGEST RESULT---' and '### PAGE:'. This parser extracts
        those sections.

        Returns a dict with keys:
            new_pages: list of {filename, title, category, summary, content}
            updates: list of {filename, content, new_summary}
            cross_refs: string
            contradictions: string

        🔧 EXTENSION POINT: Add validation — check that pages have required
        fields, warn if content seems too short, etc.
        """
        result = {
            "new_pages": [],
            "updates": [],
            "cross_refs": "",
            "contradictions": "",
        }

        # Find the ingest result block
        start_marker = "---INGEST RESULT---"
        end_marker = "---END INGEST RESULT---"

        start = text.find(start_marker)
        end = text.find(end_marker)

        if start == -1:
            # Try without the markers (LLM might have omitted them)
            body = text
        else:
            body = text[start + len(start_marker):end]

        # Parse "### PAGE:" blocks for new pages
        page_pattern = r'### PAGE: (.+?)\n### TITLE: (.+?)\n### CATEGORY: (.+?)\n---\n(.+?)(?=\n### PAGE:|\n### UPDATE:|\n## Cross-References|\n## Contradictions|---END|$)'
        for match in re.finditer(page_pattern, body, re.DOTALL):
            result["new_pages"].append({
                "filename": match.group(1).strip(),
                "title": match.group(2).strip(),
                "category": match.group(3).strip(),
                "content": match.group(4).strip(),
                "summary": self._extract_summary(match.group(4).strip()),
            })

        # Also try a simpler pattern for PAGE blocks (LLM might vary format)
        if not result["new_pages"]:
            # Simpler pattern: split on "### PAGE:"
            page_blocks = re.split(r'\n### PAGE: ', body)
            for block in page_blocks[1:]:  # skip content before first PAGE
                lines = block.strip().split("\n")
                filename = lines[0].strip() if lines else "unknown.md"

                # Find category line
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

        # Parse "### UPDATE:" blocks
        update_pattern = r'### UPDATE: (.+?)\n### CHANGE: (.+?)\n---\n(.+?)(?=\n### UPDATE:|\n### PAGE:|\n## Cross-References|\n## Contradictions|---END|$)'
        for match in re.finditer(update_pattern, body, re.DOTALL):
            result["updates"].append({
                "filename": match.group(1).strip(),
                "change_desc": match.group(2).strip(),
                "content": match.group(3).strip(),
            })

        # Parse Cross-References section
        cross_refs_match = re.search(
            r'## Cross-References\n(.*?)(?=\n## Contradictions|---END|$)',
            body, re.DOTALL
        )
        if cross_refs_match:
            result["cross_refs"] = cross_refs_match.group(1).strip()

        # Parse Contradictions section
        contradictions_match = re.search(
            r'## Contradictions?\n(.*?)(?=\n## |---END|$)',
            body, re.DOTALL
        )
        if contradictions_match:
            result["contradictions"] = contradictions_match.group(1).strip()

        return result if (result["new_pages"] or result["updates"]) else None

    def _parse_query_result(self, text: str) -> dict:
        """
        Parse the LLM's structured query output.
        """
        result = {
            "answer": text,
            "sources": "",
            "confidence": "unknown",
            "should_save": "no",
            "suggested_filename": "",
            "suggested_category": "topic",
        }

        # Extract answer
        answer_match = re.search(
            r'## Answer\n(.*?)(?=\n## Sources Used|---END|$)',
            text, re.DOTALL
        )
        if answer_match:
            result["answer"] = answer_match.group(1).strip()

        # Extract sources
        sources_match = re.search(
            r'## Sources Used\n(.*?)(?=\n## Confidence|---END|$)',
            text, re.DOTALL
        )
        if sources_match:
            result["sources"] = sources_match.group(1).strip()

        # Extract confidence
        conf_match = re.search(
            r'## Confidence\n(.*?)(?=\n## Suggested|---END|$)',
            text, re.DOTALL
        )
        if conf_match:
            result["confidence"] = conf_match.group(1).strip()

        # Extract save recommendation
        save_match = re.search(
            r'### SHOULD_SAVE: (yes|no)',
            text, re.IGNORECASE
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
        Parse the LLM's structured lint output.

        For lint, we mostly pass through the formatted report, but we could
        extract structured issue lists for programmatic processing.

        🔧 EXTENSION POINT: Parse issues into structured objects that could
        be tracked over time (e.g., "3 contradictions, 2 resolved, 1 new").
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
        Extract a one-line summary from page content.

        Tries to find the first substantive sentence, or falls back
        to the first line.
        """
        lines = [l.strip() for l in content.split("\n") if l.strip()]
        # Skip YAML frontmatter (between --- markers)
        in_frontmatter = False
        for line in lines:
            if line == "---":
                in_frontmatter = not in_frontmatter
                continue
            if in_frontmatter:
                continue
            if line.startswith("#"):
                continue
            # Found first content line
            summary = line[:120]
            if len(line) > 120:
                summary += "..."
            return summary

        return lines[0][:120] if lines else "(no content)"

    def _resolve_path(self, path: str) -> str:
        """
        Resolve a path from the config file: if relative, make it relative
        to the config file's directory.
        """
        if os.path.isabs(path):
            return path
        return os.path.normpath(os.path.join(self.config_dir, path))
