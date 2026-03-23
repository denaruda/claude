"""
Copy Forensics Skill — Analyzes text and ad copy

What it does:
  Analyzes ad copy, headlines, CTAs, and body text to extract:
  - Tone and voice
  - Structure and flow
  - Persuasion patterns
  - Emotional triggers
  - Reading level
  - Power words and phrases

Inputs:  copy_text (string) or copy_files (text files)
Outputs: copy_analysis_json + copy_patterns_report
"""

import json
from pathlib import Path
from typing import Any

import anthropic
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

console = Console()

OUTPUT_DIR = Path("outputs/copy_forensics")

COPY_FORENSICS_SYSTEM_PROMPT = """You are a Copy Forensics specialist for affiliate marketing.

Analyze ad copy to extract actionable patterns and principles.

## Analysis Framework

### STRUCTURE
- format: (headline-only | headline+body | headline+bullets | full-funnel | story | list)
- word_count: approximate
- sentence_count: approximate
- avg_sentence_length: (short <8w | medium 8-15w | long 15+w)
- reading_level: (basic | conversational | intermediate | advanced)
- paragraph_structure: how it flows

### HEADLINE
- headline_text: the actual headline
- headline_type: (question | statement | command | number | how-to | news | shock | curiosity)
- headline_formula: (e.g., "Pain + Promise", "Number + Benefit", "How to + Outcome")
- power_words: strong/emotional words used
- specificity: (vague | moderately-specific | highly-specific)
- urgency: (none | low | medium | high)

### PERSUASION PATTERNS
- primary_technique: (scarcity | authority | social-proof | reciprocity | liking | unity)
- secondary_techniques: list of others used
- objection_handling: does it pre-empt objections? how?
- proof_elements: (testimonials | statistics | before-after | demos | guarantees | none)
- risk_reversal: (money-back | free-trial | guarantee | none)

### EMOTIONAL TRIGGERS
- primary_emotion: (fear | desire | curiosity | anger | hope | pride | shame | belonging)
- secondary_emotion: another emotion targeted
- emotional_intensity: (subtle | moderate | strong | extreme)
- pain_points_addressed: list of pain points mentioned or implied
- desires_addressed: list of desires appealed to

### TONE & VOICE
- tone: (conversational | formal | aggressive | empathetic | authoritative | playful | urgent)
- pov: (first-person | second-person | third-person | mixed)
- voice_personality: describe in 3 adjectives
- brand_language_density: (low | medium | high) - how branded vs conversational

### CTA
- has_cta: true/false
- cta_text: exact text if present
- cta_type: (direct | soft | implied | urgency-driven | benefit-driven)
- cta_placement: (inline | end | repeated)

### COPY PATTERNS (reusable formulas)
- identified_formulas: list of copy formulas used (e.g., "PAS: Problem-Agitate-Solve")
- opening_hook_type: how it opens
- closing_technique: how it ends

## Output Format
Return only valid JSON. No markdown fences."""


def analyze_copy(text: str, context: str, client: anthropic.Anthropic) -> dict[str, Any]:
    """Analyze a single piece of copy."""
    try:
        response = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=2048,
            system=COPY_FORENSICS_SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": f"""Context: {context}

Copy to analyze:
---
{text}
---

Analyze this copy and return the forensics JSON."""
                }
            ]
        )

        raw = response.content[0].text.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]

        result = json.loads(raw.strip())
        result["_meta"] = {
            "text_preview": text[:100],
            "context": context,
            "char_count": len(text),
            "input_tokens": response.usage.input_tokens,
        }
        return result

    except Exception as e:
        return {"error": str(e), "_meta": {"text_preview": text[:100]}}


def run_copy_forensics(
    copy_inputs: list[dict] | list[str],
    output_dir: str | Path = OUTPUT_DIR,
    context: str = "affiliate marketing ad",
) -> dict[str, Any]:
    """
    Run copy forensics on a list of copy texts.

    Args:
        copy_inputs: List of strings (copy text) or dicts with {"text": "...", "context": "..."}
        output_dir: Directory to save output
        context: Default context description

    Returns:
        Copy analysis batch results
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    client = anthropic.Anthropic()
    results = []
    errors = []

    # Normalize inputs
    items = []
    for item in copy_inputs:
        if isinstance(item, str):
            items.append({"text": item, "context": context})
        else:
            items.append({"text": item.get("text", ""), "context": item.get("context", context)})

    console.print(f"[cyan]Running copy forensics on {len(items)} pieces of copy...[/cyan]")

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("Analyzing copy...", total=len(items))

        for i, item in enumerate(items):
            progress.update(task, description=f"Analyzing copy {i+1}/{len(items)}...")
            result = analyze_copy(item["text"], item["context"], client)

            if "error" in result:
                errors.append(result)
            else:
                results.append(result)
                out_file = output_dir / f"copy_{i+1:03d}_forensics.json"
                with open(out_file, "w") as f:
                    json.dump(result, f, indent=2)

            progress.advance(task)

    batch = {
        "total": len(items),
        "analyzed": len(results),
        "errors": len(errors),
        "results": results,
        "error_details": errors
    }

    batch_path = output_dir / "copy_forensics_batch.json"
    with open(batch_path, "w") as f:
        json.dump(batch, f, indent=2)

    console.print(f"[green]✓ Analyzed {len(results)} copy pieces[/green]")
    return batch


if __name__ == "__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser(description="Copy forensics — analyze ad copy")
    parser.add_argument("input", help="Text file with copy (one per line) or direct text")
    parser.add_argument("--output-dir", "-o", default=str(OUTPUT_DIR))
    parser.add_argument("--context", default="affiliate marketing ad")
    args = parser.parse_args()

    input_path = Path(args.input)
    if input_path.exists():
        with open(input_path) as f:
            copies = [line.strip() for line in f if line.strip()]
    else:
        copies = [args.input]

    run_copy_forensics(copies, output_dir=args.output_dir, context=args.context)
