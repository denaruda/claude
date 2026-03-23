# Video Forensics Skill

## Purpose
Analyze sequences of video frames using Claude Vision to extract pacing, narrative structure,
visual style, and emotional arc patterns from video ads.

## Inputs
- Frame directories (output from Video Frame Extractor)
- `frame_manifest.json` files
- Optional: multiple video sets for batch analysis

## Steps
1. Load frame paths from directory or manifest
2. Sample frames evenly (up to 8 frames per API call for cost efficiency)
3. Send frame sequence to Claude Vision with video forensics system prompt
4. Extract: pacing, narrative structure, visual style, scene patterns, emotional arc, performance signals
5. Save per-video forensics JSON
6. Save batch results

## What This Skill Does NOT Do
- Does not extract frames (that's Video Frame Extractor's job)
- Does not analyze audio (vision-only; audio cues are inferred from visual context)
- Does not cluster video patterns (pass output to Clustering skill)

## Outputs
- `outputs/video_forensics/<video_name>_video_forensics.json`
- `outputs/video_forensics/video_forensics_batch.json`

## Success Looks Like
Each video has a complete JSON with: pacing rhythm, narrative structure type, dominant visual style,
scene sequence pattern, emotional arc, and estimated scroll-stop power score.

## Destination
`outputs/video_forensics/`

## Key Attributes Extracted
- **Pacing:** cut speed, rhythm pattern, energy progression
- **Narrative:** structure type (AIDA/PAS/story/demo), hook type, hook duration, CTA placement
- **Visual Style:** lifestyle vs demo vs UGC vs cinematic, color grade, aspect ratio
- **Scene Patterns:** shot types, scene sequence, motion type
- **Emotional Arc:** opening → mid → closing emotion
- **Performance Signals:** scroll-stop power (1-10), hook strength, production quality, platform fit

## Usage
```bash
# Analyze a single video's frames
python skills/video_forensics.py outputs/frames/my_video/

# Analyze from manifest
python skills/video_forensics.py outputs/frames/my_video/frame_manifest.json --from-manifest

# Batch analyze multiple videos
python skills/video_forensics.py outputs/frames/video1/ outputs/frames/video2/
```
