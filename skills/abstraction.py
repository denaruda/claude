"""
Abstraction Skill — Makes recipes universal

What it does:
  Takes cluster recipes (which may contain brand-specific details)
  and strips all brand-specific information, making the rules
  universal and reusable across any brand or product category.

  Old recipe: "Red-and-white color palette with bold sans-serif fonts,
               typical of supplement brands"

  Abstract recipe: "High-contrast 2-color palette (warm dominant +
                    neutral accent) with assertive display typography"

Inputs:  recipe_files (from clustering)
Outputs: abstract_rules_json + universal_recipes
"""

import json
from pathlib import Path
from typing import Any

import anthropic
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

console = Console()

OUTPUT_DIR = Path("outputs/abstracted")

ABSTRACTION_SYSTEM_PROMPT = """You are an Abstraction specialist for creative systems.

Your job is to take cluster recipes (which describe visual patterns from specific ads/brands)
and ABSTRACT them into universal rules that work for ANY brand or product category.

## What to Strip
- Brand names, product names, company names
- Specific colors that are brand-identifying (e.g., "Coca-Cola red" → "warm red dominant")
- Category-specific language (e.g., "typical of supplement ads" → remove this)
- Platform-specific references unless universal
- Any mention of specific competitors or examples

## What to Keep & Strengthen
- The structural/compositional rules
- The emotional and psychological principles
- The visual hierarchy patterns
- The color relationship principles (not the specific colors)
- The typography style attributes
- The pacing and energy principles

## Abstraction Levels
Transform specifics into principles:
- "Nike-style bold typography" → "high-impact display sans-serif, maximum weight"
- "Instagram filter look" → "warm vintage tone with reduced clarity and faded highlights"
- "supplement brand red" → "high-energy warm primary with maximum saturation"
- "luxury watch aesthetic" → "minimal negative space, dark sophisticated palette, restrained typography"

## Output Format
For each recipe, produce an abstracted version:

```json
{
  "recipe_id": "original_cluster_id",
  "recipe_name": "Universal name (no brand refs)",
  "version": "abstracted",
  "universal_description": "Brand-agnostic one-liner",
  "core_principles": [
    "Principle 1: description",
    "Principle 2: description"
  ],
  "visual_rules": {
    "composition": {
      "rule": "universal composition rule",
      "implementation": "how to execute this"
    },
    "color": {
      "rule": "universal color principle",
      "relationships": "how colors interact",
      "temperature": "warm/cool/neutral guidance",
      "implementation": "how to apply this"
    },
    "typography": {
      "rule": "universal type principle",
      "weight_guidance": "...",
      "size_hierarchy": "...",
      "implementation": "..."
    },
    "lighting": {
      "rule": "universal lighting principle",
      "implementation": "..."
    },
    "texture_and_finish": {
      "rule": "...",
      "implementation": "..."
    }
  },
  "emotional_formula": {
    "target_feeling": "emotion to evoke",
    "mechanism": "how the visual elements create this feeling",
    "energy_level": "high/medium/low"
  },
  "use_cases": [
    "Product category / audience type this works for"
  ],
  "generation_keywords": [
    "keyword1", "keyword2"
  ]
}
```

Return a JSON object with key "abstracted_recipes" containing an array."""


def abstract_recipe(recipe: dict, client: anthropic.Anthropic) -> dict[str, Any]:
    """Abstract a single recipe to remove brand-specific details."""

    try:
        response = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=2048,
            thinking={"type": "adaptive"},
            system=ABSTRACTION_SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": f"""Here is a cluster recipe to abstract:

{json.dumps(recipe, indent=2)}

Please abstract this recipe into universal, brand-agnostic visual rules."""
                }
            ]
        )

        text = next(
            (b.text for b in response.content if b.type == "text"),
            ""
        ).strip()

        # Extract JSON
        if "```json" in text:
            start = text.find("```json") + 7
            end = text.find("```", start)
            text = text[start:end].strip()
        elif text.startswith("{"):
            pass  # Already JSON
        else:
            start = text.find("{")
            end = text.rfind("}") + 1
            if end > start:
                text = text[start:end]

        result = json.loads(text)

        # Handle wrapped response
        if "abstracted_recipes" in result:
            return result["abstracted_recipes"][0]
        return result

    except Exception as e:
        return {
            "error": str(e),
            "recipe_id": recipe.get("cluster_id", "unknown"),
            "original_recipe": recipe
        }


def run_abstraction(
    recipes_input: list[dict] | str | Path,
    output_dir: str | Path = OUTPUT_DIR,
    brand_context: str | None = None,
) -> dict[str, Any]:
    """
    Abstract cluster recipes into universal, brand-agnostic rules.

    Args:
        recipes_input: List of recipe dicts, or path to clusters.json
        output_dir: Directory to save abstracted outputs
        brand_context: Optional brand context to preserve (things to keep, not strip)

    Returns:
        Abstraction results with universal recipes
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Load data if path provided
    if isinstance(recipes_input, (str, Path)):
        with open(recipes_input) as f:
            data = json.load(f)
            recipes = data.get("clusters", data) if isinstance(data, dict) else data
    else:
        recipes = recipes_input

    if not recipes:
        console.print("[red]No recipes to abstract.[/red]")
        return {"error": "No recipes"}

    console.print(f"[cyan]Abstracting {len(recipes)} cluster recipes...[/cyan]")

    client = anthropic.Anthropic()
    abstracted = []
    errors = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("Abstracting...", total=len(recipes))

        for recipe in recipes:
            cluster_name = recipe.get("cluster_name", recipe.get("cluster_id", "unknown"))
            progress.update(task, description=f"Abstracting: {cluster_name[:40]}...")

            result = abstract_recipe(recipe, client)

            if "error" in result:
                errors.append(result)
                console.print(f"[red]  ✗ {cluster_name}: {result['error']}[/red]")
            else:
                abstracted.append(result)
                # Save individual file
                recipe_id = result.get("recipe_id", result.get("cluster_id", f"recipe_{len(abstracted)}"))
                recipe_path = output_dir / f"{recipe_id}_universal.json"
                with open(recipe_path, "w") as f:
                    json.dump(result, f, indent=2)

            progress.advance(task)

    output = {
        "total_recipes": len(recipes),
        "abstracted_count": len(abstracted),
        "error_count": len(errors),
        "abstracted_recipes": abstracted,
        "errors": errors
    }

    # Save full output
    output_path = output_dir / "universal_recipes.json"
    with open(output_path, "w") as f:
        json.dump(output, f, indent=2)

    console.print(f"[green]✓ Abstracted {len(abstracted)} recipes[/green]")
    console.print(f"[dim]Universal recipes saved to {output_dir}[/dim]")

    return output


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Abstract cluster recipes into universal rules")
    parser.add_argument("clusters_file", help="Path to clusters.json or recipes directory")
    parser.add_argument("--output-dir", "-o", default=str(OUTPUT_DIR))
    parser.add_argument("--brand-context", help="Optional brand context to preserve")
    args = parser.parse_args()

    run_abstraction(
        recipes_input=args.clusters_file,
        output_dir=args.output_dir,
        brand_context=args.brand_context,
    )
