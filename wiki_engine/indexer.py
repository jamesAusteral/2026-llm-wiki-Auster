"""
Index Manager - Maintains the content-oriented catalog (wiki/index.md).

The index is the map of the wiki. When the LLM needs to answer a query,
it reads the index first to find relevant pages, then drills into them.
This avoids the need for embedding-based RAG at small-to-medium scale.

The index is organized by category (entities, concepts, sources, topics,
comparisons) and lists every wiki page with a one-line summary.

The LLM updates the index on every ingest — adding new pages, updating
summaries for changed pages, and adjusting the total page count.

Extension points:
- Add a search() method that does keyword/fuzzy search on the index.
- Add Dataview-compatible YAML frontmatter for Obsidian integration.
- Add page metadata (tags, dates, word count) for richer filtering.
"""

import os
import re
from datetime import datetime
from typing import Optional


class IndexManager:
    """
    Manages wiki/index.md — the catalog of all wiki pages.

    The index is structured as a markdown file with sections for each
    category. Each page is listed with a link and a one-line description.
    """

    def __init__(self, config: dict):
        """
        Args:
            config: Full config dict. We read config['paths']['index_file']
                    and config['wiki'] for categories and conventions.
        """
        self.index_path = config["paths"]["index_file"]
        self.wiki_config = config.get("wiki", {})
        self.categories = self.wiki_config.get("categories", [
            "entities", "concepts", "sources", "topics", "comparisons"
        ])

    def read(self) -> str:
        """
        Read the current index content.

        Returns:
            Full text of index.md, or empty string if it doesn't exist.
        """
        if not os.path.exists(self.index_path):
            return ""
        with open(self.index_path, "r", encoding="utf-8") as f:
            return f.read()

    def update(self, new_pages: list[dict], updated_pages: list[dict]) -> None:
        """
        Update the index after an ingest operation.

        This is called by the engine after the LLM processes a source.
        New pages are added to the appropriate category sections.
        Updated pages have their summaries refreshed.

        Args:
            new_pages: List of dicts with keys:
                       'filename', 'title', 'category', 'summary'
            updated_pages: List of dicts with keys:
                           'filename', 'new_summary' (optional)
        """
        content = self.read()
        if not content:
            # If index doesn't exist, create it from scratch
            content = self._create_empty_index()

        # Process new pages — add them to the right category sections
        for page in new_pages:
            content = self._add_page_to_index(content, page)

        # Process updated pages — update their summaries
        for page in updated_pages:
            if page.get("new_summary"):
                content = self._update_page_summary(
                    content, page["filename"], page["new_summary"]
                )

        # Update the total page count and date
        content = self._update_metadata(content)

        # Write back
        os.makedirs(os.path.dirname(self.index_path), exist_ok=True)
        with open(self.index_path, "w", encoding="utf-8") as f:
            f.write(content)

    def search(self, query: str) -> list[str]:
        """
        Simple keyword search over the index.

        This is intentionally basic — just splits the query into words
        and returns lines that match. For a more sophisticated search,
        you could integrate qmd (https://github.com/tobi/qmd) or add
        BM25/TF-IDF scoring.

        Args:
            query: Search query string.

        Returns:
            List of matching lines from the index.
        """
        content = self.read()
        if not content:
            return []

        query_lower = query.lower()
        results = []

        for line in content.split("\n"):
            if query_lower in line.lower():
                results.append(line.strip())

        return results

    def get_all_page_files(self) -> list[str]:
        """
        Extract all wiki page filenames from the index.

        Returns:
            List of filenames like ['entity-llm.md', 'concept-rag.md', ...]
        """
        content = self.read()
        # Find all markdown links in the index: [[filename.md]]
        # Also match standard markdown links: [title](filename.md)
        files = set()

        # Match [[filename.md]] pattern
        for match in re.finditer(r'\[\[([^\]]+\.md)\]\]', content):
            files.add(match.group(1))

        # Match [title](filename.md) pattern
        for match in re.finditer(r'\[([^\]]+)\]\(([^)]+\.md)\)', content):
            files.add(match.group(2))

        return sorted(files)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _create_empty_index(self) -> str:
        """Generate a fresh index.md template."""
        sections = []
        sections.append("# Wiki Index\n")
        sections.append(
            "This is the catalog of all pages in this wiki. "
            "It's organized by category.\n"
        )
        sections.append("The LLM updates this file whenever pages are added, "
                        "removed, or changed.\n")
        sections.append(f"**Total pages: 0** | "
                        f"**Last updated: {datetime.now().strftime('%Y-%m-%d')}**\n")
        sections.append("\n---\n")

        category_descriptions = {
            "entities": "People, organizations, places, things — named things that exist in the world.",
            "concepts": "Ideas, theories, frameworks, techniques — abstract things you think about.",
            "sources": "Summaries of ingested source documents.",
            "topics": "Broader overviews that synthesize across entities and concepts.",
            "comparisons": "Side-by-side analysis generated from queries.",
        }

        for cat in self.categories:
            desc = category_descriptions.get(cat, f"Pages about {cat}.")
            sections.append(f"\n## {cat.capitalize()}\n")
            sections.append(f"> {desc}\n\n")
            sections.append(f"*(No {cat} pages yet)*\n")

        return "\n".join(sections)

    def _add_page_to_index(self, content: str, page: dict) -> str:
        """
        Add a new page entry to the appropriate category section.

        The entry format is:
            - [[filename.md]] — One-line summary
        """
        category = page.get("category", "sources").lower()
        if category not in self.categories:
            category = "sources"  # Default fallback

        filename = page["filename"]
        title = page.get("title", filename)
        summary = page.get("summary", "")

        # Build the entry line
        entry = f"- [[{filename}]] — {summary}\n"

        # Find the category section and the "no pages yet" placeholder
        section_header = f"## {category.capitalize()}"
        section_pos = content.find(section_header)
        if section_pos == -1:
            # Category section doesn't exist — append to end
            return content + f"\n## {category.capitalize()}\n\n{entry}\n"

        # Find the placeholder line or the next section header
        after_header = content.find("\n", section_pos) + 1
        # Check if there's a placeholder
        placeholder = f"*(No {category} pages yet)*"
        placeholder_pos = content.find(placeholder, after_header)

        if placeholder_pos != -1:
            # Replace placeholder with the first entry
            content = content.replace(placeholder, entry.rstrip(), 1)
        else:
            # Insert after the category description line
            # Find the first blank line after the section header
            insert_pos = content.find("\n\n", after_header)
            if insert_pos != -1:
                content = (content[:insert_pos + 2] +
                          entry + content[insert_pos + 2:])
            else:
                # Fallback: append to section
                content = content + entry

        return content

    def _update_page_summary(self, content: str, filename: str,
                             new_summary: str) -> str:
        """
        Update the one-line summary for an existing page in the index.
        """
        # Find the line with this filename
        pattern = f"- [[{filename}]] — "
        pos = content.find(pattern)
        if pos == -1:
            return content

        # Find end of line
        line_end = content.find("\n", pos)
        if line_end == -1:
            line_end = len(content)

        # Replace the line
        new_line = f"- [[{filename}]] — {new_summary}"
        content = content[:pos] + new_line + content[line_end:]

        return content

    def _update_metadata(self, content: str) -> str:
        """Update the total page count and last-updated date."""
        all_pages = self.get_all_page_files()
        total = len(all_pages)
        today = datetime.now().strftime("%Y-%m-%d")

        # Update or add the metadata line
        meta_line = f"**Total pages: {total}** | **Last updated: {today}**"
        # Replace existing metadata line if present
        if "**Total pages:" in content:
            content = re.sub(
                r'\*\*Total pages: \d+\*\* \| \*\*Last updated: [^*]+\*\*',
                meta_line,
                content
            )
        else:
            # Insert after the first heading
            first_heading_end = content.find("\n", content.find("# Wiki Index"))
            content = (content[:first_heading_end + 1] + "\n" +
                      meta_line + "\n" + content[first_heading_end + 1:])

        return content
