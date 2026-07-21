import pytest
from pydantic import ValidationError

from app.modules.agents.schemas import AgentCreateIn
from app.modules.agents.templates import TEMPLATES
from app.modules.agents.tools import VALID_TOOLS


def test_valid_agent():
    agent = AgentCreateIn(
        name="Report Writer",
        role="Writer",
        goal="Write weekly reports",
        tools=["search_notes", "create_draft_note"],
        output_type="draft",
        tasks=[{"name": "Outline", "instructions": "Make an outline"}],
    )
    assert agent.tools == ["search_notes", "create_draft_note"]


def test_unknown_tool_rejected():
    with pytest.raises(ValidationError, match="Unknown tools"):
        AgentCreateIn(name="X", role="r", goal="g", tools=["delete_everything"])


def test_scope_strips_unknown_keys():
    agent = AgentCreateIn(
        name="X", role="r", goal="g",
        scope={"tag_id": "abc", "evil_key": "nope", "collection_id": ""},
    )
    assert agent.scope == {"tag_id": "abc"}  # unknown + empty values dropped


def test_too_many_tasks_rejected():
    with pytest.raises(ValidationError):
        AgentCreateIn(
            name="X", role="r", goal="g",
            tasks=[{"name": f"t{i}", "instructions": "x"} for i in range(6)],
        )


def test_templates_are_valid_agent_payloads():
    """Every seeded template must pass the same validation as user agents."""
    for template in TEMPLATES:
        agent = AgentCreateIn(**template)
        assert set(agent.tools) <= VALID_TOOLS
        assert agent.output_type in ("answer", "draft")
