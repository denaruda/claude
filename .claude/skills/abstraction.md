# Abstraction Skill

## Purpose
Take cluster recipes and strip ALL brand-specific details, making the visual rules
**universal and reusable** across any brand or product category.

Before abstraction: "Red supplement brand aesthetic with aggressive bold fonts typical of pre-workout ads"
After abstraction: "High-energy warm primary palette, maximum-weight display sans-serif, urgency-forward composition"

## Inputs
- `clusters.json` or individual `*_recipe.json` files (from Clustering)
- Optional: `brand_context` — things to deliberately KEEP (e.g., "this is always for direct-response ads")

## Steps
1. Load cluster recipes
2. For each recipe, send to Claude with abstraction system prompt
3. Claude strips: brand names, product names, category clichés, platform-specific language
4. Claude strengthens: structural rules, color relationship principles, typography principles, emotional mechanics
5. Outputs a `universal_recipe` for each cluster
6. Saves individual `*_universal.json` files + combined `universal_recipes.json`

## What This Skill Does NOT Do
- Does not change the visual DNA — only removes brand noise
- Does not merge or split clusters (that's Clustering's job)
- Does not build system prompts (that's SP Builder's job)

## Outputs
- `outputs/abstracted/<recipe_id>_universal.json` — per recipe
- `outputs/abstracted/universal_recipes.json` — all combined

## Success Looks Like
You can hand any universal recipe to someone who works in a completely different product category and they can immediately execute the visual style without knowing what brand it came from.

## Destination
`outputs/abstracted/`

## Universal Recipe Format
- `universal_description` — brand-agnostic one-liner
- `core_principles` — 3–5 universal rules that define this style
- `visual_rules` — composition, color, typography, lighting, texture (each with rule + implementation)
- `emotional_formula` — target feeling + mechanism + energy level
- `use_cases` — what product types / audiences this works for
- `generation_keywords` — ready for image model prompts

## Usage
```bash
python skills/abstraction.py outputs/clusters/clusters.json
python skills/abstraction.py outputs/clusters/clusters.json --brand-context "always direct-response, never brand-awareness"
```
