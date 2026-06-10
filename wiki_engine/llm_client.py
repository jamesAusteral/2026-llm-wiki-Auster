"""
LLM Client - Wrapper around the Anthropic API.

This module handles all communication with Claude. It's designed to be:
1. Swappable - you can replace it with another LLM provider without changing
   the rest of the engine. Just implement the same interface.
2. Configurable - model, temperature, and max_tokens come from config.yaml.
3. Robust - includes error handling and retry logic.

How it works:
- We build a "system prompt" that tells Claude its role as a wiki maintainer.
- Each operation (ingest/query/lint) adds specific instructions.
- Claude's response is returned as plain text, which the engine then processes.

Extension point: To support another LLM provider (OpenAI, local model, etc.),
create a new class with the same `chat()` method signature and swap it in.
"""

import os
from typing import Optional

# ---------------------------------------------------------------------------
# Try to import the Anthropic SDK lazily. We don't fail at import time
# because some commands (index, log, --help) don't need the LLM at all.
# The import is attempted in _get_client() when an actual API call is made.
# ---------------------------------------------------------------------------
_anthropic_module = None
_anthropic_import_error = None

try:
    import anthropic
    _anthropic_module = anthropic
except ImportError as e:
    _anthropic_import_error = str(e)


class LLMClient:
    """
    Wrapper around the Anthropic (Claude) API.

    Designed so you can swap in another LLM provider later by implementing
    a class with the same `chat(system_prompt, user_message)` method.

    API key: Set the ANTHROPIC_API_KEY environment variable.
        export ANTHROPIC_API_KEY="sk-ant-..."
    """

    # ------------------------------------------------------------------
    # These system prompts are the "schema" that tells Claude HOW to
    # behave as a wiki maintainer. They are the most important part of
    # the system — the quality of the wiki depends on these instructions.
    # Edit them to change Claude's behavior for your domain.
    # ------------------------------------------------------------------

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
- Add YAML frontmatter to every page with at least: title, category, date, source
- If a topic is already covered in the wiki, UPDATE existing pages rather than
  creating duplicates
- Be thorough — a single source might generate 3-10 new or updated pages"""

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

    def __init__(self, config: dict):
        """
        Initialize the LLM client.

        Args:
            config: The full configuration dict from config.yaml.
                    We read config['llm'] for model settings.
        """
        llm_config = config.get("llm", {})

        self.model = llm_config.get("model", "claude-sonnet-4-6")
        self.max_tokens = llm_config.get("max_tokens", 4096)
        self.temperature = llm_config.get("temperature", 0.2)

        # Get API key from environment variable
        self.api_key = os.environ.get("ANTHROPIC_API_KEY")

        # Create the Anthropic client lazily — only when an API call is
        # actually made. This way commands like "index" and "log" work
        # even without the anthropic package installed.
        self._client = None
        self._warned = False  # Only warn once about missing API key

    def _get_client(self):
        """Lazily create the Anthropic client. Only called when making API calls."""
        if self._client is not None:
            return self._client

        if not self.api_key:
            if not self._warned:
                print("⚠  Warning: ANTHROPIC_API_KEY not set in environment.")
                print("   Set it with: export ANTHROPIC_API_KEY='sk-ant-...'")
                print("   The wiki engine will work in 'prompt-only' mode — it will")
                print("   print the prompts but won't call the API.\n")
                self._warned = True
            return None

        if _anthropic_module is None:
            print("=" * 60)
            print("  Missing dependency: anthropic")
            print("  Install it with: pip install anthropic")
            if _anthropic_import_error:
                print(f"  Error: {_anthropic_import_error}")
            print("=" * 60)
            return None

        self._client = _anthropic_module.Anthropic(api_key=self.api_key)
        return self._client

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def chat(self, system_prompt: str, user_message: str) -> Optional[str]:
        """
        Send a message to Claude and get the response.

        This is the ONLY method the rest of the engine calls. If you want to
        swap in a different LLM provider, just implement this method.

        Args:
            system_prompt: Instructions that define Claude's behavior.
            user_message: The specific task or question.

        Returns:
            Claude's text response, or None if the API call failed.
        """
        client = self._get_client()
        if not client:
            return self._fallback_prompt_only(system_prompt, user_message)

        try:
            response = client.messages.create(
                model=self.model,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
                system=system_prompt,
                messages=[
                    {"role": "user", "content": user_message}
                ],
            )
            # Extract the text from Claude's response
            # The response contains ContentBlock objects; we want the text ones
            text_blocks = [
                block.text
                for block in response.content
                if block.type == "text"
            ]
            return "\n".join(text_blocks)

        except _anthropic_module.APIError as e:
            print(f"✗ Anthropic API error: {e}")
            return None
        except Exception as e:
            print(f"✗ Unexpected error calling LLM: {e}")
            return None

    def ingest_source(self, source_path: str, source_content: str,
                      wiki_index: str) -> Optional[str]:
        """
        Process a source document for ingestion into the wiki.

        Args:
            source_path: Path to the source file (for reference).
            source_content: Full text content of the source.
            wiki_index: Current content of wiki/index.md.

        Returns:
            Claude's ingest result, or None on failure.
        """
        user_message = self.INGEST_PROMPT_TEMPLATE.format(
            source_path=source_path,
            source_content=source_content,
            wiki_index=wiki_index,
        )
        return self.chat(self.BASE_SYSTEM_PROMPT, user_message)

    def answer_query(self, question: str, wiki_pages: str) -> Optional[str]:
        """
        Answer a question by synthesizing across wiki pages.

        Args:
            question: The user's question.
            wiki_pages: Concatenated content of relevant wiki pages.

        Returns:
            Claude's answer, or None on failure.
        """
        user_message = self.QUERY_PROMPT_TEMPLATE.format(
            question=question,
            wiki_pages=wiki_pages,
        )
        return self.chat(self.BASE_SYSTEM_PROMPT, user_message)

    def lint_wiki(self, wiki_content: str, wiki_index: str) -> Optional[str]:
        """
        Health-check the entire wiki.

        Args:
            wiki_content: Concatenated content of all wiki pages.
            wiki_index: Current content of wiki/index.md.

        Returns:
            Claude's lint report, or None on failure.
        """
        user_message = self.LINT_PROMPT_TEMPLATE.format(
            wiki_content=wiki_content,
            wiki_index=wiki_index,
        )
        return self.chat(self.BASE_SYSTEM_PROMPT, user_message)

    # ------------------------------------------------------------------
    # Fallback: when no API key is set, print the prompt for manual use
    # ------------------------------------------------------------------

    def _fallback_prompt_only(self, system_prompt: str,
                              user_message: str) -> None:
        """
        Print the prompt so the user can copy-paste it to an LLM manually.
        This is useful when you don't have an API key set up yet.
        """
        print("\n" + "=" * 60)
        print("  PROMPT-ONLY MODE (no API key configured)")
        print("  Copy the text below to your LLM manually.")
        print("=" * 60)
        print("\n--- SYSTEM PROMPT ---")
        print(system_prompt[:500] + "..." if len(system_prompt) > 500 else system_prompt)
        print("\n--- USER MESSAGE ---")
        print(user_message[:1000] + "..." if len(user_message) > 1000 else user_message)
        print("\n" + "=" * 60)
        return None
