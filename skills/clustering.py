"""
Clustering Skill — Analyzes forensics data, creates recipes

What it does:
  Groups forensics outputs by visual/copy similarity.
  Identifies patterns across clusters.
  Creates named 'recipes' — templates capturing the essence of each cluster.

A recipe = the shared visual DNA of a group of similar high-performing ads.

Inputs:  forensics_json (from image_forensics or copy_forensics)
Outputs: clusters_json + recipe_files (one per cluster)
"""

import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Any

import anthropic
from rich.console import Console
from rich.panel import Panel
from rich.markdown import Markdown
from rich.progress import Progress, SpinnerColumn, TextColumn

console = Console()

OUTPUT_DIR = Path("outputs/clusters")

CLUSTERING_SYSTEM_PROMPT = """You are a Clustering specialist for creative analysis.

You receive forensics data from analyzed images/ads and your job is to:
1. GROUP them into visual clusters based on shared attributes
2. NAME each cluster with a memorable, descriptive label
3. CREATE a recipe for each cluster

## Clustering Logic
Group by the strongest shared attributes (pick the most discriminating features):
- Visual style (photography vs illustration vs CGI)
- Color mood (warm/energetic vs cool/premium vs neutral/trustworthy)
- Layout pattern (product-hero vs lifestyle vs before-after vs testimonial)
- Emotional energy (high-energy vs aspirational vs calm/premium)
- Ad structure (hook-heavy vs beauty-led vs social-proof-led)

## Recipe Format
A recipe captures the shared DNA of a cluster. For each cluster, create:

```json
{
  "cluster_id": "cluster_01",
  "cluster_name": "High-Energy Product Hero",
  "cluster_label_short": "energy-hero",
  "image_count": 5,
  "image_filenames": ["img1.jpg", "img2.jpg"],
  "core_dna": {
    "one_sentence_description": "Bold, product-first images with high contrast and urgent energy",
    "visual_archetype": "describe in one phrase",
    "emotional_signature": "the feeling this triggers"
  },
  "recipe": {
    "composition": {"layout": "...", "focal_point": "...", "framing": "..."},
    "color": {"palette_type": "...", "temperature": "...", "mood": "..."},
    "style": {"category": "...", "editing": "...", "texture": "..."},
    "typography": {"presence": "...", "style": "...", "weight": "..."},
    "ad_structure": {"hook_type": "...", "cta_presence": "...", "product_role": "..."},
    "emotional_tone": {"primary": "...", "energy": "..."}
  },
  "what_makes_it_work": "2-3 sentences on why this style converts",
  "when_to_use": "describe the use case / product type / audience"
}
```

## Output Format
Return a JSON object with:
- summary: cluster overview
- clusters: array of cluster objects (each with the recipe format above)
- insights: 3-5 key observations across all clusters"""


def run_clustering(
    forensics_data: list[dict] | str | Path,
    output_dir: str | Path = OUTPUT_DIR,
    min_cluster_size: int = 2,
) -> dict[str, Any]:
    """
    Cluster forensics data and generate recipes.

    Args:
        forensics_data: List of forensics dicts, or path to forensics_batch.json
        output_dir: Directory to save cluster outputs
        min_cluster_size: Minimum images per cluster (smaller clusters get merged)

    Returns:
        Clustering results with recipes
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Load data if path provided
    if isinstance(forensics_data, (str, Path)):
        with open(forensics_data) as f:
            batch = json.load(f)
            forensics_list = batch.get("results", batch) if isinstance(batch, dict) else batch
    else:
        forensics_list = forensics_data

    if not forensics_list:
        console.print("[red]No forensics data to cluster.[/red]")
        return {"error": "No data"}

    console.print(f"[cyan]Clustering {len(forensics_list)} analyzed images...[/cyan]")

    # Build a concise summary of all forensics for the LLM
    forensics_summary = []
    for item in forensics_list:
        if "error" in item:
            continue
        meta = item.get("_meta", {})
        summary = {
            "filename": meta.get("filename", "unknown"),
            "style": item.get("VISUAL STYLE", item.get("visual_style", {})),
            "color": item.get("COLOR", item.get("color", {})),
            "composition": item.get("COMPOSITION", item.get("composition", {})),
            "ad_structure": item.get("AD STRUCTURE", item.get("ad_structure", {})),
            "emotional_response": item.get("EMOTIONAL RESPONSE", item.get("emotional_response", {})),
        }
        forensics_summary.append(summary)

    client = anthropic.Anthropic()

    prompt = f"""Here is forensics data for {len(forensics_summary)} images:

{json.dumps(forensics_summary, indent=2)}

Please cluster these images and create recipes for each cluster.
Aim for {max(2, len(forensics_summary) // 4)} to {max(3, len(forensics_summary) // 2)} clusters.
Minimum cluster size: {min_cluster_size} images (merge very small clusters into the nearest match)."""

    result_text = ""

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
        transient=True
    ) as progress:
        progress.add_task("Clustering and creating recipes...", total=None)

        with client.messages.stream(
            model="claude-opus-4-6",
            max_tokens=8192,
            thinking={"type": "adaptive"},
            system=CLUSTERING_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}]
        ) as stream:
            for text in stream.text_stream:
                result_text += text

    # Parse JSON from response
    clusters_data = None
    try:
        # Try direct parse
        clusters_data = json.loads(result_text)
    except json.JSONDecodeError:
        # Try to extract JSON block
        if "```json" in result_text:
            start = result_text.find("```json") + 7
            end = result_text.find("```", start)
            if end > start:
                try:
                    clusters_data = json.loads(result_text[start:end].strip())
                except json.JSONDecodeError:
                    pass

        if not clusters_data:
            # Try to find first { ... } block
            start = result_text.find("{")
            end = result_text.rfind("}") + 1
            if end > start:
                try:
                    clusters_data = json.loads(result_text[start:end])
                except json.JSONDecodeError:
                    pass

    if not clusters_data:
        console.print("[yellow]Could not parse structured JSON, saving raw response[/yellow]")
        clusters_data = {"raw": result_text}

    # Save full clusters output
    clusters_path = output_dir / "clusters.json"
    with open(clusters_path, "w") as f:
        json.dump(clusters_data, f, indent=2)

    # Save individual recipe files
    recipes_dir = output_dir / "recipes"
    recipes_dir.mkdir(exist_ok=True)

    if "clusters" in clusters_data:
        for cluster in clusters_data["clusters"]:
            cluster_id = cluster.get("cluster_id", cluster.get("cluster_label_short", "cluster"))
            recipe_path = recipes_dir / f"{cluster_id}_recipe.json"
            with open(recipe_path, "w") as f:
                json.dump(cluster, f, indent=2)
        console.print(f"[green]✓ Created {len(clusters_data['clusters'])} cluster recipes[/green]")

    console.print(f"[dim]Clusters saved to {output_dir}[/dim]")

    if "insights" in clusters_data:
        console.print(Panel(
            "\n".join(f"• {i}" for i in clusters_data["insights"]),
            title="[bold]Key Insights[/bold]",
            border_style="cyan"
        ))

    return clusters_data


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Cluster forensics data and create recipes")
    parser.add_argument("forensics_file", help="Path to forensics_batch.json")
    parser.add_argument("--output-dir", "-o", default=str(OUTPUT_DIR))
    parser.add_argument("--min-cluster-size", type=int, default=2)
    args = parser.parse_args()

    run_clustering(
        forensics_data=args.forensics_file,
        output_dir=args.output_dir,
        min_cluster_size=args.min_cluster_size,
    )
