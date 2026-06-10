# A Better Way to Use LLMs with Documents

Most people use LLMs with documents through RAG: upload files, the LLM retrieves
chunks at query time, and generates an answer. This works but there's a fundamental
limitation — the LLM rediscovers knowledge from scratch every time. No accumulation.

## The Wiki Pattern

Instead of just retrieving from raw documents, the LLM incrementally builds and
maintains a persistent wiki — a structured collection of interlinked markdown files.

When you add a new source, the LLM:
1. Reads it thoroughly
2. Extracts key entities, concepts, and claims
3. Creates new wiki pages or updates existing ones
4. Maintains cross-references between related pages
5. Flags contradictions when new data conflicts with old claims

The key difference: the wiki is a persistent, compounding artifact. Every source
you add makes the wiki richer. Every question you ask can become a new wiki page.

## Architecture Layers

There are three layers in this system:

**Raw Sources**: Your curated collection of source documents. Articles, papers,
notes. These are immutable — the LLM reads but never modifies them.

**The Wiki**: A directory of LLM-generated markdown files. Entity pages, concept
pages, summaries, comparisons. The LLM owns this layer entirely.

**The Schema**: A configuration that tells the LLM how the wiki is structured,
what conventions to follow, and what workflows to use.

## Key Operations

**Ingest**: Process a new source. The LLM reads it, discusses key takeaways,
writes a summary, updates entity and concept pages, and logs everything.
A single source might touch 10-15 wiki pages.

**Query**: Ask questions against the wiki. The LLM searches for relevant pages,
reads them, and synthesizes an answer with citations from the wiki.

**Lint**: Health-check the wiki. Find contradictions, stale claims, orphan pages,
missing cross-references, and knowledge gaps.

## Special Files

**index.md**: A catalog of everything in the wiki, organized by category.
Each page has a link and one-line summary.

**log.md**: An append-only chronological record. Each entry has a parseable
prefix so you can grep for specific operations.

## Why This Works

Humans abandon wikis because the maintenance burden grows faster than the value.
LLMs don't get bored, don't forget cross-references, and can update 15 files
in one pass. The cost of maintenance drops to near zero.

The human's job becomes curation: finding good sources, asking good questions,
and thinking about what it all means.
