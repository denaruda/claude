#!/usr/bin/env python3
"""
AI Agent Systems — Main Pipeline Runner

The entry point for running complete pipelines or individual agents.

Usage:
  python main.py orchestrate "your brief here"
  python main.py run bulk_static_image_creation --images outputs/images/
  python main.py agent image_forensics outputs/images/*.jpg
  python main.py grade agents/image_downloader.py
  python main.py build "An agent that resizes images to standard ad sizes"

Pipelines:
  bulk_static_image_creation  — Download → Forensics → Cluster → Abstract → SP Builder
  video_analysis              — Download → Extract Frames → Video Forensics → Cluster → Abstract → SP Builder
"""

import json
import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.markdown import Markdown

console = Console()


def cmd_orchestrate(brief: str):
    """Run the orchestrator with a brief."""
    from agents.orchestrator import run_orchestrator
    result = run_orchestrator(brief)

    if result["plan"]:
        plan = result["plan"]
        # Show agent sequence as a table
        table = Table(title="Execution Plan", show_header=True, border_style="cyan")
        table.add_column("Step", justify="center", style="cyan", width=6)
        table.add_column("Agent", style="bold")
        table.add_column("Task")

        for agent in plan.get("agents", []):
            table.add_row(
                str(agent.get("step", "")),
                agent.get("agent_id", ""),
                agent.get("task", "")
            )
        console.print(table)
    return result


def cmd_run_pipeline(pipeline_name: str, **kwargs):
    """Run a complete predefined pipeline."""
    from data.roster import load_roster
    roster = json.loads((Path("data/roster.json")).read_text())

    pipeline = roster["pipelines"].get(pipeline_name)
    if not pipeline:
        console.print(f"[red]Pipeline '{pipeline_name}' not found.[/red]")
        console.print(f"Available: {list(roster['pipelines'].keys())}")
        return

    console.print(Panel(
        f"[bold]{pipeline['name']}[/bold]\n{pipeline['description']}",
        title="Running Pipeline",
        border_style="cyan"
    ))

    if pipeline_name == "bulk_static_image_creation":
        _run_bulk_static(**kwargs)
    elif pipeline_name == "video_analysis":
        _run_video_analysis(**kwargs)
    else:
        console.print(f"[yellow]Pipeline '{pipeline_name}' defined in roster but not yet implemented in runner.[/yellow]")
        console.print("Use individual agent commands instead.")


def _run_bulk_static(
    images_dir: str | None = None,
    image_urls: list[str] | None = None,
    brand_brief: str = "",
    target_model: str = "general",
):
    """Run the full bulk static image creation pipeline."""
    from skills.image_forensics import run_image_forensics
    from skills.clustering import run_clustering
    from skills.abstraction import run_abstraction
    from skills.sp_builder import run_sp_builder

    steps = [
        ("Image Forensics", None),
        ("Clustering", None),
        ("Abstraction", None),
        ("SP Builder", None),
    ]

    # Step 1: Forensics
    console.print("\n[bold cyan]Step 1/4: Image Forensics[/bold cyan]")
    if images_dir:
        image_paths = list(Path(images_dir).glob("*.jpg")) + \
                      list(Path(images_dir).glob("*.png")) + \
                      list(Path(images_dir).glob("*.webp"))
    else:
        console.print("[red]No images provided. Use --images-dir or download images first.[/red]")
        return

    forensics = run_image_forensics(image_paths)

    # Step 2: Clustering
    console.print("\n[bold cyan]Step 2/4: Clustering[/bold cyan]")
    clusters = run_clustering(forensics["results"])

    # Step 3: Abstraction
    console.print("\n[bold cyan]Step 3/4: Abstraction[/bold cyan]")
    recipes = run_abstraction(clusters.get("clusters", []))

    # Step 4: SP Builder
    console.print("\n[bold cyan]Step 4/4: SP Builder[/bold cyan]")
    if not brand_brief:
        brand_brief = console.input("[bold yellow]Enter brand brief:[/bold yellow] ")

    system_prompts = run_sp_builder(
        universal_recipes=recipes.get("abstracted_recipes", []),
        brand_brief=brand_brief,
        target_model=target_model,
    )

    console.print(Panel(
        f"[green]Pipeline complete![/green]\n"
        f"System prompts saved to: outputs/system_prompts/\n"
        f"Built {system_prompts.get('built_count', 0)} system prompts",
        title="Done",
        border_style="green"
    ))


def _run_video_analysis(
    video_dir: str | None = None,
    social_urls: list[str] | None = None,
    brand_brief: str = "",
    target_model: str = "general",
):
    """Run the full video analysis pipeline."""
    from agents.social_downloader import batch_download
    from agents.video_frame_extractor import batch_extract
    from skills.video_forensics import run_video_forensics
    from skills.clustering import run_clustering
    from skills.abstraction import run_abstraction
    from skills.sp_builder import run_sp_builder

    # Step 1: Download (if URLs provided)
    if social_urls:
        console.print("\n[bold cyan]Step 1/5: Downloading Videos[/bold cyan]")
        batch_download(social_urls, output_dir="outputs/social")
        video_dir = "outputs/social"

    if not video_dir:
        console.print("[red]No videos provided.[/red]")
        return

    # Step 2: Extract frames
    console.print("\n[bold cyan]Step 2/5: Extracting Frames[/bold cyan]")
    batch_extract(video_dir, output_dir="outputs/frames", mode="interval", interval_seconds=1.0)

    # Step 3: Video forensics
    console.print("\n[bold cyan]Step 3/5: Video Forensics[/bold cyan]")
    frame_dirs = [d for d in Path("outputs/frames").iterdir() if d.is_dir()]
    video_forensics = run_video_forensics(frame_dirs)

    # Step 4: Clustering
    console.print("\n[bold cyan]Step 4/5: Clustering[/bold cyan]")
    clusters = run_clustering(video_forensics["results"])

    # Step 5: Abstraction + SP Builder
    console.print("\n[bold cyan]Step 5/5: Abstraction + SP Builder[/bold cyan]")
    recipes = run_abstraction(clusters.get("clusters", []))

    if not brand_brief:
        brand_brief = console.input("[bold yellow]Enter brand brief:[/bold yellow] ")

    run_sp_builder(
        universal_recipes=recipes.get("abstracted_recipes", []),
        brand_brief=brand_brief,
        target_model=target_model,
    )


def cmd_agent(agent_name: str, args: list[str]):
    """Run a single agent by name."""
    agent_map = {
        "image_forensics": ("skills.image_forensics", "run_image_forensics", {"image_paths": args}),
        "clustering":      ("skills.clustering",      "run_clustering",      {"forensics_data": args[0] if args else None}),
        "abstraction":     ("skills.abstraction",     "run_abstraction",     {"recipes_input": args[0] if args else None}),
        "sp_builder":      ("skills.sp_builder",      "run_sp_builder",      {"universal_recipes": args[0] if args else None, "brand_brief": args[1] if len(args) > 1 else ""}),
        "image_downloader":("agents.image_downloader","run_image_downloader",{"urls": args}),
        "video_forensics": ("skills.video_forensics", "run_video_forensics", {"video_inputs": args}),
        "copy_forensics":  ("skills.copy_forensics",  "run_copy_forensics",  {"copy_inputs": args}),
        "social_downloader":("agents.social_downloader","batch_download",    {"urls": args}),
    }

    if agent_name not in agent_map:
        console.print(f"[red]Unknown agent: {agent_name}[/red]")
        console.print(f"Available: {list(agent_map.keys())}")
        return

    module_name, func_name, kwargs = agent_map[agent_name]
    module = __import__(module_name, fromlist=[func_name])
    func = getattr(module, func_name)
    return func(**{k: v for k, v in kwargs.items() if v is not None})


def cmd_list():
    """List all available agents and pipelines."""
    roster = json.loads(Path("data/roster.json").read_text())

    table = Table(title="AI Agent Team Roster", show_header=True, border_style="bright_blue")
    table.add_column("Agent ID", style="cyan")
    table.add_column("Name", style="bold")
    table.add_column("Role")
    table.add_column("Can Spawn", justify="center")

    for agent_id, agent in roster["agents"].items():
        table.add_row(
            agent_id,
            agent["name"],
            agent["role"],
            "✓" if agent.get("can_spawn") else "—"
        )
    console.print(table)

    console.print()
    pipeline_table = Table(title="Pipelines", show_header=True, border_style="cyan")
    pipeline_table.add_column("Pipeline ID", style="cyan")
    pipeline_table.add_column("Name", style="bold")
    pipeline_table.add_column("Steps", justify="center")

    for pipe_id, pipeline in roster["pipelines"].items():
        pipeline_table.add_row(pipe_id, pipeline["name"], str(len(pipeline["steps"])))
    console.print(pipeline_table)


def main():
    if len(sys.argv) < 2:
        console.print(Panel(
            Markdown(__doc__),
            title="[bold]AI Agent Systems[/bold]",
            border_style="bright_blue"
        ))
        cmd_list()
        return

    command = sys.argv[1]
    rest = sys.argv[2:]

    if command == "orchestrate":
        brief = " ".join(rest) if rest else console.input("[bold yellow]Brief:[/bold yellow] ")
        cmd_orchestrate(brief)

    elif command == "run":
        if not rest:
            console.print("[red]Usage: python main.py run <pipeline_name>[/red]")
            return
        pipeline = rest[0]
        kwargs = {}
        i = 1
        while i < len(rest):
            if rest[i].startswith("--"):
                key = rest[i][2:].replace("-", "_")
                if i + 1 < len(rest) and not rest[i+1].startswith("--"):
                    kwargs[key] = rest[i+1]
                    i += 2
                else:
                    kwargs[key] = True
                    i += 1
            else:
                i += 1
        cmd_run_pipeline(pipeline, **kwargs)

    elif command == "agent":
        if not rest:
            console.print("[red]Usage: python main.py agent <agent_name> [args...][/red]")
            return
        cmd_agent(rest[0], rest[1:])

    elif command == "grade":
        if not rest:
            console.print("[red]Usage: python main.py grade <agent_file>[/red]")
            return
        from agents.agent_builder import grade_agent
        grade_agent(Path(rest[0]))

    elif command == "build":
        requirements = " ".join(rest)
        if not requirements:
            requirements = console.input("[bold yellow]Agent requirements:[/bold yellow] ")
        from agents.agent_builder import build_agent
        build_agent(requirements)

    elif command in ("list", "ls"):
        cmd_list()

    else:
        console.print(f"[red]Unknown command: {command}[/red]")
        console.print("Commands: orchestrate, run, agent, grade, build, list")


if __name__ == "__main__":
    main()
