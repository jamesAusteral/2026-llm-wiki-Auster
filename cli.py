#!/usr/bin/env python3
"""
LLM Wiki CLI — Command-line interface to the wiki engine.

Usage:
    python cli.py ingest <source_file>     Process a new source
    python cli.py query "<question>"       Ask a question
    python cli.py query --save "<q>"       Ask and auto-save answer
    python cli.py lint                     Health-check the wiki
    python cli.py index                    Show the wiki index
    python cli.py log                      Show recent activity

Examples:
    # Add an article to the wiki
    python cli.py ingest raw/my-article.md

    # Ask a question across all ingested sources
    python cli.py query "What is the main argument about X?"

    # Check the wiki for issues
    python cli.py lint

    # See what's in the wiki
    python cli.py index

    # See recent operations
    python cli.py log --last 10

Setup:
    1. pip install -r requirements.txt
    2. export ANTHROPIC_API_KEY="sk-ant-..."
    3. python cli.py --help

The CLI is intentionally simple. As the system grows, you might add:
- A web interface (Flask/FastAPI)
- A TUI (Textual/urwid)
- An MCP server for integration with IDEs
"""

import argparse
import os
import sys

# Add the project root to the path so we can import wiki_engine
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from wiki_engine import WikiEngine


def main():
    parser = argparse.ArgumentParser(
        description="LLM Wiki — Build a persistent knowledge base with AI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python cli.py ingest raw/my-article.md
  python cli.py query "What are the key themes?"
  python cli.py lint
  python cli.py index
  python cli.py log
        """,
    )

    parser.add_argument(
        "--config", "-c",
        default="config.yaml",
        help="Path to config file (default: config.yaml)",
    )

    subparsers = parser.add_subparsers(dest="command", help="Operation to perform")

    # ---- ingest ----
    ingest_parser = subparsers.add_parser(
        "ingest",
        help="Process source document(s) into the wiki",
        description="""
Read source document(s), ask the LLM to extract key information,
create new wiki pages, update existing ones, and maintain the index.

Single file mode:
  python cli.py ingest raw/my-article.md

Batch mode (process entire directory tree):
  python cli.py ingest --batch raw/pku-minic

Supported formats: .md (markdown), .txt (plain text).
        """,
    )
    ingest_parser.add_argument(
        "source",
        nargs="?",  # Optional — can use --batch instead
        help="Path to a single source document to ingest",
    )
    ingest_parser.add_argument(
        "--batch", "-b",
        metavar="DIR",
        help="Batch-ingest all .md/.txt files in a directory (recursive)",
    )
    ingest_parser.add_argument(
        "--no-recursive",
        action="store_true",
        help="With --batch: only process files in the top-level directory",
    )
    ingest_parser.add_argument(
        "--sort", "-s",
        choices=["name", "none"],
        default="name",
        help="With --batch: file ordering (default: name — natural sort order)",
    )

    # ---- query ----
    query_parser = subparsers.add_parser(
        "query",
        help="Ask a question against the wiki",
        description="""
Search the wiki index, read relevant pages, and ask the LLM to
synthesize an answer with citations.

If the answer is valuable, the LLM may suggest saving it as a new
wiki page. Use --save to auto-save, or respond 'y' when prompted.

Example:
  python cli.py query "What is the transformer architecture?"
  python cli.py query --save "Compare RAG and wiki-based approaches"
        """,
    )
    query_parser.add_argument(
        "question",
        help="The question to answer (wrap in quotes if it contains spaces)",
    )
    query_parser.add_argument(
        "--save", "-s",
        action="store_true",
        help="Automatically save the answer as a wiki page if recommended",
    )

    # ---- lint ----
    subparsers.add_parser(
        "lint",
        help="Health-check the wiki for issues",
        description="""
Read all wiki pages and check for:
- Contradictions between pages
- Stale or outdated information
- Orphan pages with no incoming links
- Important concepts missing their own page
- Missing cross-references
- Knowledge gaps

Run this periodically to keep the wiki healthy.

Example:
  python cli.py lint
        """,
    )

    # ---- index ----
    subparsers.add_parser(
        "index",
        help="Display the wiki index",
        description="Show the catalog of all wiki pages, organized by category.",
    )

    # ---- log ----
    log_parser = subparsers.add_parser(
        "log",
        help="Show recent wiki activity",
        description="Display the chronological log of operations.",
    )
    log_parser.add_argument(
        "--last", "-n",
        type=int,
        default=10,
        help="Show last N entries (default: 10)",
    )

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    # ---- Handle commands that don't need the engine ----
    if args.command == "index":
        engine = WikiEngine(args.config)
        content = engine.index.read()
        if content:
            print(content)
        else:
            print("(Wiki index is empty)")
        return

    if args.command == "log":
        engine = WikiEngine(args.config)
        entries = engine.log.get_recent_entries(args.last)
        if entries:
            print("\n".join(entries))
        else:
            print("(Log is empty — ingest a source to get started)")
        return

    # ---- Handle commands that need the engine + LLM ----
    engine = WikiEngine(args.config)

    if args.command == "ingest":
        # Batch mode: ingest all files in a directory
        if args.batch:
            engine.ingest_directory(
                args.batch,
                recursive=not args.no_recursive,
                sort_by=args.sort,
            )
        # Single file mode
        elif args.source:
            success = engine.ingest(args.source)
            if not success:
                sys.exit(1)
        else:
            print("✗ Please specify a source file, or use --batch DIR for a directory.")
            print("   Example: python cli.py ingest raw/my-article.md")
            print("   Example: python cli.py ingest --batch raw/pku-minic")
            sys.exit(1)

    elif args.command == "query":
        result = engine.query(args.question, save_answer=args.save)
        if result is None:
            sys.exit(1)

    elif args.command == "lint":
        result = engine.lint()
        if result is None:
            sys.exit(1)


if __name__ == "__main__":
    main()
