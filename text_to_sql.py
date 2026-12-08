"""LangChain Text-to-SQL agent and trace generation."""

from __future__ import annotations

import re
from typing import Any

from langchain.agents import create_agent
from langchain_core.messages import BaseMessage

from harness import DatabaseHarness, load_harness_file
from llm import get_model


SQL_BLOCK = re.compile(r"```sql\s*(.*?)```", re.IGNORECASE | re.DOTALL)


def build_agent(harness: DatabaseHarness):
    """Create an agent from the fixed model/tools and selected harness snapshot."""
    return create_agent(
        model=get_model(),
        tools=harness.tools(),
        system_prompt=load_harness_file(harness.plugin_path, "system_prompt.md"),
        name="text_to_sql",
    )


def _message_dict(message: BaseMessage) -> dict[str, Any]:
    return message.model_dump(mode="json", exclude_none=True)


def extract_sql(messages: list[BaseMessage], calls: list[dict[str, Any]]) -> str | None:
    """Prefer the last executed query, falling back to a final fenced SQL block."""
    executed = [call["args"]["sql"] for call in calls if call["tool"] == "execute_sql"]
    if executed:
        return executed[-1]
    for message in reversed(messages):
        content = message.content if isinstance(message.content, str) else ""
        match = SQL_BLOCK.search(content)
        if match:
            return match.group(1).strip().rstrip(";")
    return None


def run_example(example: dict[str, Any], harness: DatabaseHarness) -> dict[str, Any]:
    """Run one benchmark example and return a serializable unevaluated trace."""
    user_prompt = f"Question: {example['question']}\nEvidence: {example.get('evidence') or 'None'}"
    state = build_agent(harness).invoke(
        {"messages": [{"role": "user", "content": user_prompt}]},
        config={"recursion_limit": 40},
    )
    messages = state["messages"]
    return {
        "question_id": example["question_id"],
        "db_id": example["db_id"],
        "question": example["question"],
        "evidence": example.get("evidence", ""),
        "reference_sql": example["SQL"],
        "predicted_sql": extract_sql(messages, harness.calls),
        "messages": [_message_dict(message) for message in messages],
        "tool_calls": harness.calls,
    }
