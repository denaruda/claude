"""
Agent Builder — Grades existing agents and builds new ones

What it does:
  - Grades existing agent files against a quality rubric
  - Identifies gaps in the roster
  - Builds new agent Python files + skill markdown files
  - Updates roster.json when adding new agents

This is the meta-agent: it builds and improves the other agents.
"""

import json
import re
import sys
from pathlib import Path
from typing import Any

import anthropic
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn

console = Console()

OUTPUT_DIR = Path("outputs/agent_builder")
AGENTS_DIR = Path("agents")
SKILLS_DIR = Path("skills")
CLAUDE_SKILLS_DIR = Path(".claude/skills")
ROSTER_PATH = Path("data/roster.json")

GRADING_SYSTEM_PROMPT = """You are an Agent Quality Grader for an AI agent system.

You evaluate agent Python files against a quality rubric and produce actionable feedback.

## Grading Rubric (score each 1–10)

1. **clarity_of_purpose** — Does the agent have exactly ONE clearly defined job?
2. **input_handling** — Does it handle missing/malformed inputs gracefully with clear errors?
3. **system_prompt_quality** — Is the LLM system prompt tight, specific, well-structured, and complete?
4. **output_structure** — Does output follow a consistent, parseable JSON schema? Is it documented?
5. **error_handling** — Does it fail loudly and clearly vs silently swallowing errors?
6. **handoff_readiness** — Can the next pipeline agent consume its output without transformation?
7. **observability** — Does it log progress clearly (rich console, spinner, progress bars)?
8. **idempotency** — Can it be run twice on the same input without issues or side effects?

## Output Format
Return JSON:
{
  "agent_name": "...",
  "overall_score": 7.5,
  "dimension_scores": {
    "clarity_of_purpose": {"score": 8, "notes": "..."},
    "input_handling": {"score": 6, "notes": "...", "issue": "..."},
    ...
  },
  "critical_issues": ["list of blocking problems"],
  "improvements": ["specific, actionable fix descriptions"],
  "strengths": ["what it does well"],
  "fix_priority": ["ordered list of what to fix first"]
}"""

BUILDER_SYSTEM_PROMPT = """You are an Agent Builder for an AI affiliate marketing creative system.

You build new Python agents that fit perfectly into the existing pipeline.

## Existing Agent Patterns
All agents follow this structure:
1. Module docstring with: What it does, Inputs, Outputs
2. `run_<agent_name>()` function as main entry point — returns a dict
3. Rich console output (Console, Progress bars, Panels)
4. JSON manifest saved to output directory
5. `if __name__ == "__main__":` with argparse CLI
6. Error handling that returns `{"status": "error", "message": "..."}` dicts

## Key Rules
- ONLY use libraries already in requirements.txt OR standard library
- ALWAYS use `anthropic.Anthropic()` client (never hardcode keys)
- ALWAYS use streaming for LLM calls: `client.messages.stream(...)`
- ALWAYS save outputs to a configurable `output_dir`
- ALWAYS return a manifest dict from the main function
- NEVER print raw exceptions — wrap in rich console error messages
- Keep agents FOCUSED — one job, done well

## What to Build
When asked to build a new agent, produce:
1. The complete Python agent file (ready to save and run)
2. A Claude Code skill markdown file for it
3. A roster entry JSON to add to data/roster.json

Return as JSON:
{
  "agent_filename": "agents/my_agent.py",
  "agent_code": "...(complete Python file)...",
  "skill_filename": ".claude/skills/my-agent.md",
  "skill_content": "...(complete markdown)...",
  "roster_entry": {
    "id": "my_agent",
    "name": "My Agent",
    "role": "...",
    "description": "...",
    "inputs": [...],
    "outputs": [...],
    "can_spawn": false
  }
}"""


def grade_agent(agent_path: Path) -> dict[str, Any]:
    """Grade an existing agent file against the quality rubric."""
    if not agent_path.exists():
        return {"error": f"File not found: {agent_path}"}

    code = agent_path.read_text()
    client = anthropic.Anthropic()

    console.print(f"[cyan]Grading {agent_path.name}...[/cyan]")

    result_text = ""
    with Progress(SpinnerColumn(), TextColumn("{task.description}"), console=console, transient=True) as p:
        p.add_task("Analyzing agent...", total=None)
        with client.messages.stream(
            model="claude-opus-4-6",
            max_tokens=2048,
            system=GRADING_SYSTEM_PROMPT,
            messages=[{
                "role": "user",
                "content": f"Grade this agent file:\n\n```python\n{code}\n```"
            }]
        ) as stream:
            for text in stream.text_stream:
                result_text += text

    # Parse JSON
    grade = None
    try:
        grade = json.loads(result_text)
    except json.JSONDecodeError:
        if "```json" in result_text:
            start = result_text.find("```json") + 7
            end = result_text.find("```", start)
            try:
                grade = json.loads(result_text[start:end].strip())
            except json.JSONDecodeError:
                pass
        if not grade:
            start = result_text.find("{")
            end = result_text.rfind("}") + 1
            if end > start:
                try:
                    grade = json.loads(result_text[start:end])
                except json.JSONDecodeError:
                    pass

    if not grade:
        grade = {"raw": result_text, "error": "Could not parse grade JSON"}

    # Display grade table
    if "dimension_scores" in grade:
        table = Table(title=f"Grade Report: {agent_path.name}", show_header=True)
        table.add_column("Dimension", style="cyan")
        table.add_column("Score", justify="center")
        table.add_column("Notes", style="dim")

        for dim, data in grade["dimension_scores"].items():
            score = data.get("score", "?")
            notes = data.get("notes", data.get("issue", ""))[:80]
            color = "green" if score >= 8 else "yellow" if score >= 6 else "red"
            table.add_row(dim.replace("_", " ").title(), f"[{color}]{score}/10[/{color}]", notes)

        console.print(table)
        console.print(f"\n[bold]Overall Score:[/bold] {grade.get('overall_score', '?')}/10")

    # Save grade report
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    report_path = OUTPUT_DIR / f"{agent_path.stem}_grade.json"
    with open(report_path, "w") as f:
        json.dump(grade, f, indent=2)
    console.print(f"[dim]Grade report saved: {report_path}[/dim]")

    return grade


def build_agent(requirements: str) -> dict[str, Any]:
    """Build a new agent from requirements."""
    client = anthropic.Anthropic()

    console.print(f"[cyan]Building new agent...[/cyan]")
    console.print(f"[dim]Requirements: {requirements[:100]}...[/dim]")

    # Load existing agent examples for context
    example_code = ""
    example_agent = AGENTS_DIR / "image_downloader.py"
    if example_agent.exists():
        example_code = f"\n## Example Agent (image_downloader.py)\n```python\n{example_agent.read_text()[:2000]}\n...\n```"

    result_text = ""
    with Progress(SpinnerColumn(), TextColumn("{task.description}"), console=console, transient=True) as p:
        p.add_task("Building agent...", total=None)
        with client.messages.stream(
            model="claude-opus-4-6",
            max_tokens=8192,
            thinking={"type": "adaptive"},
            system=BUILDER_SYSTEM_PROMPT,
            messages=[{
                "role": "user",
                "content": f"""Build a new agent with these requirements:

{requirements}

{example_code}

Return the complete agent code, skill markdown, and roster entry as JSON."""
            }]
        ) as stream:
            for text in stream.text_stream:
                result_text += text

    # Parse JSON
    result = None
    try:
        result = json.loads(result_text)
    except json.JSONDecodeError:
        if "```json" in result_text:
            start = result_text.find("```json") + 7
            end = result_text.find("```", start)
            try:
                result = json.loads(result_text[start:end].strip())
            except json.JSONDecodeError:
                pass
        if not result:
            start = result_text.find("{")
            end = result_text.rfind("}") + 1
            if end > start:
                try:
                    result = json.loads(result_text[start:end])
                except json.JSONDecodeError:
                    pass

    if not result:
        console.print("[red]Could not parse builder output[/red]")
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        raw_path = OUTPUT_DIR / "new_agent_raw.txt"
        raw_path.write_text(result_text)
        return {"error": "Parse failed", "raw_saved_to": str(raw_path)}

    # Save the generated files
    saved = []

    if "agent_filename" in result and "agent_code" in result:
        agent_path = Path(result["agent_filename"])
        agent_path.parent.mkdir(parents=True, exist_ok=True)
        agent_path.write_text(result["agent_code"])
        saved.append(str(agent_path))
        console.print(f"[green]✓ Agent saved: {agent_path}[/green]")

    if "skill_filename" in result and "skill_content" in result:
        skill_path = Path(result["skill_filename"])
        skill_path.parent.mkdir(parents=True, exist_ok=True)
        skill_path.write_text(result["skill_content"])
        saved.append(str(skill_path))
        console.print(f"[green]✓ Skill saved: {skill_path}[/green]")

    if "roster_entry" in result and ROSTER_PATH.exists():
        roster = json.loads(ROSTER_PATH.read_text())
        agent_id = result["roster_entry"].get("id")
        if agent_id:
            roster["agents"][agent_id] = result["roster_entry"]
            ROSTER_PATH.write_text(json.dumps(roster, indent=2))
            console.print(f"[green]✓ Roster updated: {agent_id}[/green]")

    result["saved_files"] = saved
    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Agent Builder — grade or build agents")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--grade", metavar="AGENT_FILE", help="Grade an existing agent file")
    group.add_argument("--build", metavar="REQUIREMENTS", help="Build a new agent from requirements")
    parser.add_argument("--fix", action="store_true", help="Apply fixes after grading (with --grade)")
    args = parser.parse_args()

    if args.grade:
        grade = grade_agent(Path(args.grade))
        if args.fix and "improvements" in grade:
            console.print(Panel(
                Markdown("\n".join(f"- {i}" for i in grade["improvements"])),
                title="[bold yellow]Suggested Fixes[/bold yellow]",
                border_style="yellow"
            ))
    elif args.build:
        build_agent(args.build)
