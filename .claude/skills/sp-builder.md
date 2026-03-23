# SP Builder Skill (System Prompt Builder)

## Purpose
Take universal recipes + a brand brief and build a **production-ready system prompt**
for image generation models. This is the final step — the output is what you paste into
your image generation setup and trigger with simple user requests.

Install once. Use whenever. Like a custom GPT, but for image generation.

## Inputs
- `universal_recipes.json` (from Abstraction)
- `brand_brief` — brand name, product, target audience, tone, what to avoid
- `target_model` — `flux` | `midjourney` | `dalle3` | `stable-diffusion` | `ideogram` | `general`
- Optional: `select_recipes` — specific recipe IDs to build prompts for (builds all if omitted)

## Steps
1. Load universal recipes
2. For each recipe + brand brief combination, build a system prompt
3. Structure: Role → Core Aesthetic → Technical Specs → Color → Composition → Typography → Mood → Negatives → Format
4. Include calibration table for different use cases (product shot, lifestyle, etc.)
5. Include example user prompts to pair with the system prompt
6. Save `.json` (full) + `.txt` (copy-paste ready) for each

## What This Skill Does NOT Do
- Does not generate images (it builds the prompt that drives image generation)
- Does not brand-strip content (that's Abstraction's job)
- Does not validate if the prompt works (that's a human review step)

## Outputs
- `outputs/system_prompts/<recipe_id>_system_prompt.json` — full SP with metadata
- `outputs/system_prompts/<recipe_id>_system_prompt.txt` — plain text, copy-paste ready
- `outputs/system_prompts/sp_manifest.json` — all SPs + usage guide

## Success Looks Like
You paste the system prompt into your image generation tool.
You type "woman drinking coffee, morning light" as the user prompt.
You get 10 consistent images that match the visual recipe.
Every image feels like it belongs to the same campaign.

## Destination
`outputs/system_prompts/`

## System Prompt Structure (generated)
1. **Role** — "You are a [style] photographer/artist specializing in..."
2. **Core Aesthetic** — 2–3 sentence visual signature
3. **Technical Specs** — Camera, lens, lighting (even for CGI)
4. **Color Palette** — Specific color relationship guidance
5. **Composition Rules** — Framing, focal point, negative space
6. **Typography** — If/how text appears
7. **Mood & Tone** — Emotional target
8. **What to Avoid** — Critical negatives for consistency
9. **Output Format** — Aspect ratio, resolution guidance

## Usage
```bash
python skills/sp_builder.py outputs/abstracted/universal_recipes.json \
  "Premium supplement brand targeting men 25-40. Bold, results-driven. Never soft or feminine." \
  --target-model flux

python skills/sp_builder.py outputs/abstracted/universal_recipes.json \
  "Wellness brand for women 30-45. Clean, aspirational, natural." \
  --target-model midjourney \
  --select-recipes cluster_01 cluster_03
```
