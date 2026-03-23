# Copy Forensics Skill

## Purpose
Analyze ad copy, headlines, CTAs, and body text to extract tone, structure,
persuasion patterns, reading level, and emotional triggers.

Same as Image Forensics — but for words instead of pixels.

## Inputs
- Plain text strings (ad copy)
- Text files (one piece of copy per line, or full ad copy per file)
- Optional: context description (e.g., "Facebook ad for weight loss supplement")

## Steps
1. Load copy text(s)
2. Send each piece to Claude with copy forensics system prompt
3. Extract structured data: structure, headline, persuasion patterns, emotional triggers, tone, CTA, copy formulas
4. Save per-copy `copy_<n>_forensics.json`
5. Save batch `copy_forensics_batch.json`

## What This Skill Does NOT Do
- Does not analyze images or video (vision-only skills handle that)
- Does not generate copy (it analyzes existing copy)
- Does not cluster patterns (pass output to Clustering skill)

## Outputs
- `outputs/copy_forensics/copy_<n>_forensics.json`
- `outputs/copy_forensics/copy_forensics_batch.json`

## Success Looks Like
Each piece of copy has a complete JSON with: headline formula, primary persuasion technique,
emotional triggers, tone, CTA type, and identified copy formulas (PAS, AIDA, etc.).

## Destination
`outputs/copy_forensics/`

## Key Attributes Extracted
- **Structure:** format, word count, reading level, sentence length pattern
- **Headline:** type, formula (e.g., "Pain + Promise"), power words, specificity, urgency
- **Persuasion:** primary technique, social proof type, risk reversal, objection handling
- **Emotional Triggers:** primary/secondary emotion, pain points, desires addressed
- **Tone & Voice:** conversational vs formal, POV, voice personality, brand language density
- **CTA:** text, type, placement
- **Copy Formulas:** PAS, AIDA, BAB, 4Ps, FAB — whichever are detected

## Usage
```bash
# Analyze a single piece of copy
python skills/copy_forensics.py "Stop wasting money on supplements that don't work..."

# Analyze a file with multiple copies
python skills/copy_forensics.py my_ads.txt --context "Facebook ads for supplements"

# Analyze with custom output directory
python skills/copy_forensics.py ads.txt --output-dir outputs/my_copy_analysis
```
