# Image Forensics Skill

## Purpose
Analyze images using Claude Vision to extract structured visual data.
Produces a forensics JSON for each image — the raw material for clustering and abstraction.

## Inputs
- Image files (`.jpg`, `.png`, `.webp`, `.gif`)
- Glob patterns (e.g., `outputs/images/*.jpg`)
- Optional: analysis depth (standard | deep)

## Steps
1. Load each image and encode to base64
2. Send to Claude Vision with the forensics system prompt
3. Extract structured JSON covering: composition, color, typography, visual style, ad structure, emotional response, audience signals
4. Save individual `<filename>_forensics.json` per image
5. Save batch `forensics_batch.json` with all results

## What This Skill Does NOT Do
- Does not cluster or group images (that's Clustering's job)
- Does not make brand judgments (purely visual data extraction)
- Does not download images (that's Image Downloader's job)

## Outputs
- `outputs/forensics/<filename>_forensics.json` — per image
- `outputs/forensics/forensics_batch.json` — all results combined

## Success Looks Like
Each image has a clean JSON with all fields populated.
No "error" keys in results. Color, composition, style, and emotional attributes all extracted.

## Destination
`outputs/forensics/`

## Key Attributes Extracted
- **Composition:** layout_type, focal_point, framing, negative_space
- **Color:** dominant_colors, harmony, temperature, saturation, mood
- **Typography:** style, weight, hierarchy, position
- **Visual Style:** photography vs CGI vs illustration, editing style
- **Ad Structure:** hook type, product prominence, CTA presence
- **Emotional Response:** primary/secondary emotion, energy level, aspiration type
- **Audience Signals:** age target, gender skew, lifestyle signals, income signals

## Usage
```bash
python skills/image_forensics.py outputs/images/*.jpg
python skills/image_forensics.py path/to/image.png --output-dir outputs/forensics
```
