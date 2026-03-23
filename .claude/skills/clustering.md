# Clustering Skill

## Purpose
Group forensics outputs by visual/copy similarity and create named **recipes** —
templates that capture the shared visual DNA of each cluster.

Think of a recipe as: "Here are 12 ads that all feel the same. Here's WHY they feel the same, distilled into rules."

## Inputs
- `forensics_batch.json` (from Image Forensics or Copy Forensics)
- Optional: `cluster_config` — target number of clusters, min cluster size

## Steps
1. Load forensics batch data
2. Build a concise summary of all items for the LLM
3. Send to Claude with clustering system prompt
4. Claude groups items by shared attributes (style, color mood, layout, energy, ad structure)
5. For each cluster: assign name, label, and generate a recipe JSON
6. Save clusters + individual recipe files

## What This Skill Does NOT Do
- Does not strip brand details (that's Abstraction's job)
- Does not build system prompts (that's SP Builder's job)
- Does not re-analyze raw images (needs pre-computed forensics)

## Outputs
- `outputs/clusters/clusters.json` — all clusters with recipes
- `outputs/clusters/recipes/<cluster_id>_recipe.json` — individual recipe files
- Console: key insights panel showing cross-cluster observations

## Success Looks Like
- 3–8 distinct, named clusters (for a set of 20–200 images)
- Each cluster has a memorable name + one-sentence description
- Recipes have clear visual rules that are repeatable
- Insights reveal something non-obvious about the ad set

## Destination
`outputs/clusters/`

## Recipe Format
Each recipe captures:
- `core_dna` — one-sentence description + visual archetype + emotional signature
- `recipe` — composition, color, style, typography, ad_structure, emotional_tone
- `what_makes_it_work` — why this style converts
- `when_to_use` — audience / product / use case fit

## Usage
```bash
python skills/clustering.py outputs/forensics/forensics_batch.json
python skills/clustering.py outputs/forensics/forensics_batch.json --min-cluster-size 3
```
