# 01 — Product Vision

## The One-Sentence Pitch

Cortex remembers everything you've written so you don't have to — and turns that memory into answers, connections, and new ideas.

## Problem

Notes apps are write-only graveyards. People capture thousands of notes, PDFs, clips, and meeting minutes and then never find them again. Search is keyword-only, relationships between ideas are invisible, and the knowledge never compounds.

## Solution

A Second Brain that:

1. **Captures anything** — markdown, plain text, PDFs, DOCX, HTML, URLs, images (OCR), audio (transcription), and a built-in editor.
2. **Understands everything on ingest** — every document is automatically cleaned, summarized, tagged, embedded, and linked into a knowledge graph of people, projects, concepts, organizations, meetings, and tasks.
3. **Answers in natural language** — hybrid semantic search and RAG chat over the whole knowledge base, with citations.
4. **Compounds** — smart connections surface duplicates, contradictions, gaps, and orphans; learning mode turns notes into flashcards and spaced repetition; productivity views roll notes up into daily/weekly reviews.
5. **Works for you** — specialized agents (Research, Writing, Planning, Meeting, Learning Coach, Project Manager, Code Assistant) act on the knowledge base with tool calling.

## Personas

- **The Knowledge Worker** — meetings, projects, decisions. Wants "what did we decide about X and who owns it?"
- **The Learner** — books, courses, papers. Wants summaries, flashcards, spaced repetition, and "connect this new idea to what I already know."
- **The Writer/Researcher** — clips, sources, drafts. Wants "draft an article on X using only my own notes, with citations."

## Product Principles

1. **Capture must be frictionless** — ingestion never blocks on AI processing; enrichment happens asynchronously.
2. **AI output is always attributable** — every answer cites the notes it came from; every AI-created link records its provenance and confidence.
3. **The user owns the graph** — AI suggests links, duplicates, and merges; the user confirms destructive actions. AI never silently deletes or merges.
4. **Degrade gracefully** — if the LLM provider is down, capture, search (keyword), and browsing still work.
5. **Local-friendly** — the provider abstraction supports Ollama so a privacy-conscious user can run fully local.

## Feature Map

| Area | Features |
|------|----------|
| Capture | Editor, file upload (PDF/DOCX/MD/TXT/HTML/images/audio), URL clipper, API ingestion |
| Enrichment | Clean, summarize, keywords, entities (people/orgs/projects/dates), topics, category, action items, questions-answered, flashcards, embeddings |
| Organization | Tags, collections, backlinks, bidirectional links, importance, custom metadata |
| Knowledge Graph | Typed entities and relations, visualization, traversal, backlinks panel |
| Search | Hybrid (vector + keyword + metadata filters + graph expansion), reranking |
| Chat | RAG with citations, conversation memory, compare/contradict/summarize, streaming |
| Smart Connections | Duplicates, similar, contradictions, outdated, orphans, gaps, suggested links |
| Productivity | Daily/weekly/monthly reviews, task rollups, deadlines, meeting summaries |
| Learning | Flashcards, quizzes, spaced repetition (FSRS), progress tracking |
| Writing | Drafts grounded exclusively in the knowledge base, with citations |
| Agents | 7 specialized agents with scoped tool access |

## Non-Goals (v1)

- Real-time multiplayer editing (single-user workspaces first; sharing later)
- Mobile native apps (responsive web first)
- Browser extension (Phase 5+; URL ingestion endpoint covers the need initially)
- End-to-end encryption (at-rest + in-transit encryption in v1; E2EE conflicts with server-side AI processing)

## Commercial Trajectory

Multi-tenancy (workspaces), RBAC, usage metering hooks, and per-workspace rate limits are built in from Phase 1 — retrofitting tenancy is the most expensive mistake a would-be SaaS can make. Billing integration (Stripe) is deferred until after Phase 7 but the metering data model exists from the start.
