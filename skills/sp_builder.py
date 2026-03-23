"""
SP Builder (System Prompt Builder) Skill — Builds System Prompts

What it does:
  Takes universal recipes (from abstraction) and a simple brand brief,
  then packs everything into a structured, production-ready system prompt
  for use with image generation models (DALL-E 3, Midjourney, Flux, Stable Diffusion, etc.)

  The system prompt is what you install once into an image generation setup,
  then trigger with simple user requests like "make me 10 images for product X".

Inputs:  abstract_rules_json + brand_brief
Outputs: system_prompt_file (ready to paste) + sp_manifest
"""

import json
from pathlib import Path
from typing import Any

import anthropic
from rich.console import Console
from rich.panel import Panel
from rich.syntax import Syntax
from rich.progress import Progress, SpinnerColumn, TextColumn

console = Console()

OUTPUT_DIR = Path("outputs/system_prompts")

SP_BUILDER_SYSTEM_PROMPT = """You are a System Prompt Builder for AI image generation.

You receive universal visual recipes and a brand brief, and you build
a production-ready system prompt that:
1. Encodes the visual DNA from the recipes
2. Adapts it to the specific brand/product
3. Outputs consistent, high-quality images when triggered

## What Makes a Great Image Generation System Prompt

### Structure (in this order):
1. **Role Definition** — What kind of photographer/artist is generating this?
2. **Core Aesthetic** — The visual signature in 2-3 sentences
3. **Technical Specs** — Camera, lens, lighting setup (even for CGI/illustration)
4. **Color Palette** — Specific guidance on color relationships
5. **Composition Rules** — How to frame and position elements
6. **Typography Rules** — If text should appear, how it looks
7. **Mood & Tone** — The emotional target
8. **What to Avoid** — The negatives (critical for consistency)
9. **Output Format** — Aspect ratio, resolution guidance

### Calibration Table
Include a table showing how to adjust the prompt for different use cases:
| Use Case | Modifier |
|----------|----------|
| Product shot | "isolated product on [surface]..." |
| Lifestyle | "person using product in [context]..." |

### Token Efficiency
- Use dense, descriptive phrases (not sentences)
- Use commas to separate concepts
- Keep most important rules at the start
- Limit to ~500-800 tokens for the core system prompt

## Output Format
Return a JSON object with:
- system_prompt: the actual system prompt text (ready to use)
- usage_guide: brief instructions for using this prompt
- example_user_prompts: 3-5 example user messages to pair with this
- calibration_table: variations for different use cases
- model_recommendations: which image generation models work best with this style
- estimated_consistency_score: 1-10 how consistent outputs will be"""


def build_system_prompt(
    universal_recipe: dict,
    brand_brief: str,
    target_model: str,
    client: anthropic.Anthropic,
) -> dict[str, Any]:
    """Build a system prompt from a universal recipe and brand brief."""

    prompt = f"""## Universal Recipe
{json.dumps(universal_recipe, indent=2)}

## Brand Brief
{brand_brief}

## Target Image Model
{target_model}

Build a production-ready system prompt for this brand using the recipe above."""

    try:
        result_text = ""
        with client.messages.stream(
            model="claude-opus-4-6",
            max_tokens=4096,
            thinking={"type": "adaptive"},
            system=SP_BUILDER_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}]
        ) as stream:
            for text in stream.text_stream:
                result_text += text

        # Parse JSON
        parsed = None
        text = result_text.strip()

        if "```json" in text:
            start = text.find("```json") + 7
            end = text.find("```", start)
            text = text[start:end].strip()

        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            start = text.find("{")
            end = text.rfind("}") + 1
            if end > start:
                parsed = json.loads(text[start:end])

        if not parsed:
            parsed = {"system_prompt": result_text, "raw": True}

        parsed["_meta"] = {
            "recipe_id": universal_recipe.get("recipe_id", "unknown"),
            "brand_brief": brand_brief[:200],
            "target_model": target_model,
        }

        return parsed

    except Exception as e:
        return {
            "error": str(e),
            "recipe_id": universal_recipe.get("recipe_id", "unknown")
        }


def run_sp_builder(
    universal_recipes: list[dict] | str | Path,
    brand_brief: str,
    target_model: str = "general",
    output_dir: str | Path = OUTPUT_DIR,
    select_recipes: list[str] | None = None,
) -> dict[str, Any]:
    """
    Build system prompts from universal recipes + a brand brief.

    Args:
        universal_recipes: List of recipe dicts, or path to universal_recipes.json
        brand_brief: Description of the brand, product, target audience
        target_model: Target image generation model (e.g., 'flux', 'midjourney', 'dalle3', 'general')
        output_dir: Directory to save system prompts
        select_recipes: Optional list of recipe_ids to use (uses all if None)

    Returns:
        Results dict with all system prompts
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Load data
    if isinstance(universal_recipes, (str, Path)):
        with open(universal_recipes) as f:
            data = json.load(f)
            recipes = data.get("abstracted_recipes", data) if isinstance(data, dict) else data
    else:
        recipes = universal_recipes

    # Filter if specific recipes requested
    if select_recipes:
        recipes = [r for r in recipes if r.get("recipe_id") in select_recipes]

    if not recipes:
        console.print("[red]No recipes found.[/red]")
        return {"error": "No recipes"}

    console.print(f"[cyan]Building {len(recipes)} system prompts...[/cyan]")
    console.print(f"[dim]Brand: {brand_brief[:80]}...[/dim]")
    console.print(f"[dim]Target model: {target_model}[/dim]")

    client = anthropic.Anthropic()
    results = []
    errors = []

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("Building system prompts...", total=len(recipes))

        for recipe in recipes:
            recipe_name = recipe.get("recipe_name", recipe.get("recipe_id", "unknown"))
            progress.update(task, description=f"Building SP: {recipe_name[:40]}...")

            result = build_system_prompt(recipe, brand_brief, target_model, client)

            if "error" in result and len(result) == 2:
                errors.append(result)
                console.print(f"[red]  ✗ {recipe_name}: {result['error']}[/red]")
            else:
                results.append(result)
                # Save individual system prompt
                recipe_id = recipe.get("recipe_id", f"sp_{len(results)}")
                sp_path = output_dir / f"{recipe_id}_system_prompt.json"
                with open(sp_path, "w") as f:
                    json.dump(result, f, indent=2)

                # Also save just the prompt text for easy copy-paste
                if "system_prompt" in result:
                    txt_path = output_dir / f"{recipe_id}_system_prompt.txt"
                    with open(txt_path, "w") as f:
                        f.write(result["system_prompt"])

            progress.advance(task)

    output = {
        "total_recipes": len(recipes),
        "built_count": len(results),
        "error_count": len(errors),
        "brand_brief": brand_brief,
        "target_model": target_model,
        "system_prompts": results,
        "errors": errors
    }

    # Save manifest
    manifest_path = output_dir / "sp_manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(output, f, indent=2)

    console.print(f"[green]✓ Built {len(results)} system prompts[/green]")
    console.print(f"[dim]System prompts saved to {output_dir}[/dim]")

    # Show first system prompt as preview
    if results and "system_prompt" in results[0]:
        console.print(Panel(
            Syntax(results[0]["system_prompt"][:600] + "...", "text", theme="monokai"),
            title=f"[bold]Preview: {results[0].get('_meta', {}).get('recipe_id', 'System Prompt')}[/bold]",
            border_style="green"
        ))

    return output


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Build system prompts from universal recipes")
    parser.add_argument("recipes_file", help="Path to universal_recipes.json")
    parser.add_argument("brand_brief", help="Brand and product description")
    parser.add_argument("--target-model", default="general",
                        choices=["general", "flux", "midjourney", "dalle3", "stable-diffusion", "ideogram"])
    parser.add_argument("--output-dir", "-o", default=str(OUTPUT_DIR))
    parser.add_argument("--select-recipes", nargs="+", help="Specific recipe IDs to use")
    args = parser.parse_args()

    run_sp_builder(
        universal_recipes=args.recipes_file,
        brand_brief=args.brand_brief,
        target_model=args.target_model,
        output_dir=args.output_dir,
        select_recipes=args.select_recipes,
    )
