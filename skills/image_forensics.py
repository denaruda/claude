"""
Image Forensics Skill — Extracts image data using Claude Vision

What it does:
  Analyzes images to extract structured data about:
  - Composition & layout
  - Color palette & mood
  - Typography presence and style
  - Visual hierarchy
  - Emotional tone
  - Style attributes (photographic, illustrative, CGI, etc.)
  - Target audience signals
  - Ad structure (headline, hook, CTA placement)

Inputs:  image files (local paths or URLs)
Outputs: forensics_json per image + summary forensics_report
"""

import base64
import json
import os
from pathlib import Path
from typing import Any

import anthropic
from rich.console import Console
from rich.progress import Progress, BarColumn, TextColumn, SpinnerColumn

console = Console()

OUTPUT_DIR = Path("outputs/forensics")

FORENSICS_SYSTEM_PROMPT = """You are an Image Forensics specialist for affiliate marketing creative production.

Your job is to analyze images with extreme precision and extract structured data that can be used to:
1. Understand what makes an image work
2. Cluster similar images together
3. Build reusable system prompts for image generation

## Analysis Framework
For each image, extract the following attributes:

### COMPOSITION
- layout_type: (rule-of-thirds | centered | asymmetric | grid | diagonal | chaotic)
- focal_point: where the eye goes first
- subject_position: (left | center | right | top | bottom | full-bleed)
- negative_space: (heavy | moderate | minimal | none)
- depth: (flat | shallow | deep)
- framing: (tight | medium | wide | extreme-wide)

### COLOR
- dominant_colors: [list of 3-5 hex codes or color names]
- color_harmony: (monochromatic | analogous | complementary | triadic | tetradic | neutral)
- temperature: (warm | cool | neutral | mixed)
- saturation: (vivid | muted | desaturated | black-and-white)
- contrast: (high | medium | low)
- mood_from_color: (energetic | calm | luxurious | playful | serious | trustworthy | urgent)

### TYPOGRAPHY (if present)
- has_text: true/false
- headline_style: (bold | thin | script | sans | serif | display | handwritten)
- font_weight: (light | regular | medium | bold | black)
- text_hierarchy_levels: number of distinct text sizes
- text_position: (top | center | bottom | overlay | separate)
- text_color_contrast: (high | medium | low)

### VISUAL STYLE
- style_category: (photography | illustration | CGI | mixed-media | graphic-design | collage)
- photography_style: (studio | lifestyle | editorial | product | ugc | documentary)
- editing_style: (raw | polished | filmic | hyper-real | vintage | minimal | dark)
- texture: (clean | grungy | organic | digital | paper | fabric)
- border_treatment: (none | soft-edge | hard-edge | frame | irregular)

### AD STRUCTURE (for marketing images)
- has_hook: true/false — does it have a clear attention-grabber?
- hook_type: (visual | text | curiosity | shock | beauty | social-proof)
- product_visible: true/false
- product_prominence: (hero | supporting | absent)
- cta_present: true/false
- cta_style: (button | text | implied | none)
- social_proof_elements: (testimonial | rating | before-after | badge | none)

### EMOTIONAL RESPONSE
- primary_emotion: single word
- secondary_emotion: single word
- energy_level: (high | medium | low)
- aspiration_type: (status | transformation | belonging | safety | pleasure | none)

### AUDIENCE SIGNALS
- apparent_age_target: (18-24 | 25-34 | 35-44 | 45-54 | 55+)
- gender_skew: (male | female | neutral)
- lifestyle_signals: [list of lifestyle cues visible]
- income_signals: (mass-market | mid-tier | premium | luxury)

## Output Format
Respond ONLY with valid JSON. No explanations. No markdown fences. Pure JSON object."""


def encode_image(image_path: Path) -> tuple[str, str]:
    """Encode image to base64 and detect media type."""
    ext = image_path.suffix.lower()
    media_types = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".gif": "image/gif",
        ".webp": "image/webp",
    }
    media_type = media_types.get(ext, "image/jpeg")

    with open(image_path, "rb") as f:
        data = base64.standard_b64encode(f.read()).decode("utf-8")

    return data, media_type


def analyze_image(image_path: Path | str, client: anthropic.Anthropic) -> dict[str, Any]:
    """Analyze a single image and return forensics data."""
    image_path = Path(image_path)

    if not image_path.exists():
        return {"error": f"File not found: {image_path}", "filename": image_path.name}

    try:
        image_data, media_type = encode_image(image_path)
    except Exception as e:
        return {"error": f"Cannot read image: {e}", "filename": image_path.name}

    try:
        response = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=2048,
            system=FORENSICS_SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media_type,
                                "data": image_data,
                            }
                        },
                        {
                            "type": "text",
                            "text": "Analyze this image and return the forensics JSON."
                        }
                    ]
                }
            ]
        )

        text = response.content[0].text.strip()

        # Strip any accidental markdown fences
        if text.startswith("```"):
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]

        forensics = json.loads(text)
        forensics["_meta"] = {
            "filename": image_path.name,
            "path": str(image_path),
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        }
        return forensics

    except json.JSONDecodeError as e:
        return {
            "error": f"JSON parse error: {e}",
            "raw_response": response.content[0].text if response else "",
            "_meta": {"filename": image_path.name}
        }
    except Exception as e:
        return {"error": str(e), "_meta": {"filename": image_path.name}}


def run_image_forensics(
    image_paths: list[str | Path],
    output_dir: str | Path = OUTPUT_DIR,
    save_individual: bool = True,
) -> dict[str, Any]:
    """
    Run image forensics on a list of images.

    Args:
        image_paths: List of image file paths
        output_dir: Directory to save forensics output
        save_individual: Save individual JSON files per image

    Returns:
        Forensics results dict with all analyses
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    client = anthropic.Anthropic()
    results = []
    errors = []

    console.print(f"[cyan]Running image forensics on {len(image_paths)} images...[/cyan]")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        console=console
    ) as progress:
        task = progress.add_task("Analyzing images...", total=len(image_paths))

        for path in image_paths:
            path = Path(path)
            progress.update(task, description=f"Analyzing {path.name[:40]}...")

            forensics = analyze_image(path, client)

            if "error" in forensics:
                errors.append(forensics)
                console.print(f"[red]  ✗ {path.name}: {forensics['error']}[/red]")
            else:
                results.append(forensics)
                if save_individual:
                    out_file = output_dir / f"{path.stem}_forensics.json"
                    with open(out_file, "w") as f:
                        json.dump(forensics, f, indent=2)

            progress.advance(task)

    # Save full batch results
    batch_output = {
        "total_analyzed": len(results),
        "total_errors": len(errors),
        "results": results,
        "errors": errors
    }

    batch_path = output_dir / "forensics_batch.json"
    with open(batch_path, "w") as f:
        json.dump(batch_output, f, indent=2)

    console.print(f"[green]✓ Analyzed: {len(results)} images[/green]")
    if errors:
        console.print(f"[red]✗ Errors: {len(errors)}[/red]")
    console.print(f"[dim]Results saved to {output_dir}[/dim]")

    return batch_output


if __name__ == "__main__":
    import argparse
    import glob

    parser = argparse.ArgumentParser(description="Image forensics — extract visual data from images")
    parser.add_argument("images", nargs="+", help="Image files or glob patterns")
    parser.add_argument("--output-dir", "-o", default=str(OUTPUT_DIR))
    parser.add_argument("--no-individual", action="store_true", help="Don't save per-image JSON files")
    args = parser.parse_args()

    # Expand globs
    all_paths = []
    for pattern in args.images:
        expanded = glob.glob(pattern)
        all_paths.extend(expanded if expanded else [pattern])

    run_image_forensics(
        image_paths=all_paths,
        output_dir=args.output_dir,
        save_individual=not args.no_individual,
    )
