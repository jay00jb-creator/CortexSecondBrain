"""The tool catalog agents may be granted. Deliberately small and safe:
every tool is tenant-scoped and writes are draft-only."""

TOOL_CATALOG = {
    "search_notes": {
        "label": "Search notes",
        "description": "Hybrid semantic + keyword search over the knowledge base (within scope).",
    },
    "read_note": {
        "label": "Read full notes",
        "description": "Read the complete content of the most relevant notes, not just snippets.",
    },
    "create_draft_note": {
        "label": "Create draft note",
        "description": (
            "Save the result as a DRAFT note for you to review and publish. "
            "Never edits existing notes."
        ),
    },
}

VALID_TOOLS = set(TOOL_CATALOG)
