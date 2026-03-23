"""
Orchestrator Agent — Project Manager & Roster Builder

The Orchestrator:
1. Reads the brief from the user
2. Reads the roster of available specialists
3. Selects the right agents for the job
4. Defines the sequence and handoffs
5. Delegates tasks and assembles the final output

The Orchestrator IS the glue. You brief once. It handles the rest.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any

import anthropic
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.progress import Progress, SpinnerColumn, TextColumn

console = Console()

ROSTER_PATH = Path(__file__).parent.parent / "data" / "roster.json"

ORCHESTRATOR_SYSTEM_PROMPT = """You are the Orchestrator — the Project Manager of an AI agent team for affiliate marketing creative production.

Your team roster is provided to you. Your job is:
1. READ the brief carefully
2. IDENTIFY which agents are needed from the roster
3. DEFINE the exact sequence and handoffs between agents
4. OUTPUT a structured task plan in JSON

## Your Thinking Process
- What is the end goal? (images, videos, copy, system prompts?)
- What inputs do we have? (raw images, video URLs, existing copy?)
- Which pipeline fits best? (bulk_static_image_creation, video_analysis, custom?)
- Which agents are needed and in what order?
- What does each agent receive and produce?

## Output Format
Always respond with a structured JSON plan followed by a human-readable summary:

```json
{
  "plan_id": "unique_id",
  "goal": "one-line goal statement",
  "pipeline": "pipeline_name or 'custom'",
  "agents": [
    {
      "step": 1,
      "agent_id": "agent_id_from_roster",
      "task": "specific task description",
      "inputs": {"key": "value"},
      "outputs": ["expected_output_1", "expected_output_2"],
      "depends_on": []
    }
  ],
  "estimated_outputs": ["final output description"],
  "notes": "any important caveats or decisions"
}
```

## Rules
- NEVER hallucinate agents that aren't in the roster
- ALWAYS define explicit inputs and outputs for each step
- If you need an agent that doesn't exist, note it in the plan as a gap
- Keep the pipeline as short as possible — don't add unnecessary steps
- The user reviews the FINAL output only. Every handoff is automatic."""


def load_roster() -> dict:
    with open(ROSTER_PATH) as f:
        return json.load(f)


def format_roster_for_prompt(roster: dict) -> str:
    """Format the roster as a concise context block for the LLM."""
    lines = ["## Available Agents\n"]
    for agent_id, agent in roster["agents"].items():
        lines.append(f"### {agent['name']} (`{agent_id}`)")
        lines.append(f"**Role:** {agent['role']}")
        lines.append(f"**What it does:** {agent['description']}")
        lines.append(f"**Inputs:** {', '.join(agent['inputs'])}")
        lines.append(f"**Outputs:** {', '.join(agent['outputs'])}")
        lines.append("")

    lines.append("## Available Pipelines\n")
    for pipe_id, pipeline in roster["pipelines"].items():
        lines.append(f"### {pipeline['name']} (`{pipe_id}`)")
        lines.append(f"{pipeline['description']}")
        for step in pipeline["steps"]:
            lines.append(f"  Step {step['step']}: `{step['agent']}` — {step['task']}")
        lines.append("")

    return "\n".join(lines)


def run_orchestrator(brief: str, verbose: bool = True) -> dict[str, Any]:
    """
    Run the orchestrator with a brief and return a task plan.

    Args:
        brief: The user's project brief
        verbose: Whether to show rich console output

    Returns:
        dict with 'plan' (parsed JSON) and 'summary' (human-readable text)
    """
    roster = load_roster()
    roster_context = format_roster_for_prompt(roster)

    client = anthropic.Anthropic()

    messages = [
        {
            "role": "user",
            "content": f"""## Roster Context
{roster_context}

## Your Brief
{brief}

Please analyze this brief and produce a structured task plan."""
        }
    ]

    if verbose:
        console.print(Panel(
            f"[bold cyan]Brief:[/bold cyan]\n{brief}",
            title="[bold]Orchestrator[/bold]",
            border_style="cyan"
        ))
        console.print()

    result_text = ""

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
        transient=True
    ) as progress:
        task = progress.add_task("Orchestrator is planning...", total=None)

        with client.messages.stream(
            model="claude-opus-4-6",
            max_tokens=4096,
            thinking={"type": "adaptive"},
            system=ORCHESTRATOR_SYSTEM_PROMPT,
            messages=messages,
        ) as stream:
            for text in stream.text_stream:
                result_text += text

        progress.remove_task(task)

    # Parse out the JSON plan from the response
    plan_json = None
    summary = result_text

    # Extract JSON block
    if "```json" in result_text:
        start = result_text.find("```json") + 7
        end = result_text.find("```", start)
        if end > start:
            try:
                plan_json = json.loads(result_text[start:end].strip())
            except json.JSONDecodeError:
                pass

    if verbose:
        console.print(Panel(
            Markdown(result_text),
            title="[bold green]Task Plan[/bold green]",
            border_style="green"
        ))

    return {
        "plan": plan_json,
        "summary": summary,
        "raw_response": result_text,
        "roster": roster
    }


def interactive_session():
    """Run an interactive orchestrator session."""
    console.print(Panel(
        "[bold]AI Agent Team — Orchestrator[/bold]\n"
        "Brief your project and I'll build the agent pipeline.\n"
        "Type [bold cyan]quit[/bold cyan] to exit.",
        title="Welcome",
        border_style="bright_blue"
    ))

    conversation_history = []
    roster = load_roster()
    roster_context = format_roster_for_prompt(roster)
    client = anthropic.Anthropic()

    while True:
        console.print()
        brief = console.input("[bold yellow]Your brief:[/bold yellow] ").strip()

        if brief.lower() in ("quit", "exit", "q"):
            console.print("[dim]Goodbye.[/dim]")
            break

        if not brief:
            continue

        # Add to conversation
        conversation_history.append({
            "role": "user",
            "content": f"## Roster Context\n{roster_context}\n\n## Brief\n{brief}"
                       if not conversation_history
                       else brief
        })

        result_text = ""
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console,
            transient=True
        ) as progress:
            progress.add_task("Orchestrator planning...", total=None)

            with client.messages.stream(
                model="claude-opus-4-6",
                max_tokens=4096,
                thinking={"type": "adaptive"},
                system=ORCHESTRATOR_SYSTEM_PROMPT,
                messages=conversation_history,
            ) as stream:
                for text in stream.text_stream:
                    result_text += text

        conversation_history.append({
            "role": "assistant",
            "content": result_text
        })

        console.print(Panel(
            Markdown(result_text),
            title="[bold green]Orchestrator Response[/bold green]",
            border_style="green"
        ))


if __name__ == "__main__":
    if len(sys.argv) > 1:
        brief = " ".join(sys.argv[1:])
        result = run_orchestrator(brief)
        if result["plan"]:
            # Save plan to file
            plan_path = Path("outputs") / f"plan_{result['plan'].get('plan_id', 'latest')}.json"
            plan_path.parent.mkdir(exist_ok=True)
            with open(plan_path, "w") as f:
                json.dump(result["plan"], f, indent=2)
            console.print(f"\n[dim]Plan saved to {plan_path}[/dim]")
    else:
        interactive_session()
