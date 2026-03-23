"""
Video Forensics Skill — Analyzes video frames and motion patterns

What it does:
  Analyzes video frames using Claude Vision to extract:
  - Pacing and rhythm
  - Visual transitions and cuts
  - Narrative structure (hook, body, CTA)
  - Audio/music cues (from frame context)
  - Motion and energy patterns
  - Scene composition patterns

Inputs:  video_files or frame_images (from video_frame_extractor)
Outputs: video_forensics_json + video_forensics_report
"""

import base64
import json
from pathlib import Path
from typing import Any

import anthropic
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn

console = Console()

OUTPUT_DIR = Path("outputs/video_forensics")

VIDEO_FORENSICS_SYSTEM_PROMPT = """You are a Video Forensics specialist for affiliate marketing creative production.

You analyze sequences of video frames to understand how video ads are constructed.

## Analysis Framework

### PACING
- estimated_fps_pattern: (fast-cut <2s | medium 2-5s | slow 5s+ per scene)
- total_estimated_duration: based on frame count and spacing
- pacing_rhythm: (constant | accelerating | decelerating | varied | rhythmic)
- energy_progression: how energy changes across the video

### NARRATIVE STRUCTURE
- structure_type: (AIDA | PAS | story | demo | testimonial | montage | before-after | hybrid)
- opening_hook_type: (visual-shock | question | statement | beauty | action | problem)
- hook_duration_estimate: how long before the main message
- cta_placement: (end-only | multiple | throughout | none-visible)
- narrative_arc: describe the story or flow

### VISUAL STYLE
- dominant_style: (lifestyle | product-demo | talking-head | animation | ugc | cinematic | hybrid)
- color_grade: (natural | warm | cool | high-contrast | desaturated | vibrant)
- aspect_ratio: (9:16 | 16:9 | 1:1 | 4:5 | other)
- on_screen_text: (none | minimal | heavy | subtitles | overlay-heavy)
- transitions: (hard-cut | fade | match-cut | whip-pan | none-visible)

### SCENE COMPOSITION PATTERNS
Analyze the sequence of frames as a whole:
- scene_types: list of scene types appearing (product close-up, lifestyle, face-camera, etc.)
- scene_sequence_pattern: how scene types alternate
- dominant_shot_types: (close-up | medium | wide | extreme-close-up | aerial)
- motion_type: (static | handheld | tracking | mixed)

### AUDIO SIGNALS (inferred from visual cues)
- music_energy_inferred: (high-energy | ambient | none)
- caption_presence: are subtitles/captions visible?
- voiceover_signals: any evidence of voiceover text on screen?

### EMOTIONAL ARC
- opening_emotion: first feeling created
- mid_emotion: peak emotional moment
- closing_emotion: how it ends
- overall_emotional_journey: describe the arc

### AD PERFORMANCE SIGNALS
- scroll_stop_power: estimated 1-10
- hook_strength: (weak | medium | strong | very-strong)
- production_quality: (ugc-style | mid-tier | professional | premium)
- platform_optimization: which platform this seems built for

## Output Format
Return only valid JSON. No markdown fences."""


def analyze_frame_sequence(
    frame_paths: list[Path],
    client: anthropic.Anthropic,
    max_frames_per_call: int = 8,
) -> dict[str, Any]:
    """Analyze a sequence of video frames."""

    # Sample frames evenly if too many
    if len(frame_paths) > max_frames_per_call:
        step = len(frame_paths) // max_frames_per_call
        frame_paths = frame_paths[::step][:max_frames_per_call]

    content = []

    for i, frame_path in enumerate(frame_paths):
        try:
            ext = frame_path.suffix.lower()
            media_types = {".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                          ".png": "image/png", ".webp": "image/webp"}
            media_type = media_types.get(ext, "image/jpeg")

            with open(frame_path, "rb") as f:
                data = base64.standard_b64encode(f.read()).decode("utf-8")

            content.append({
                "type": "text",
                "text": f"Frame {i+1} (filename: {frame_path.name}):"
            })
            content.append({
                "type": "image",
                "source": {"type": "base64", "media_type": media_type, "data": data}
            })
        except Exception as e:
            console.print(f"[yellow]  ⚠ Could not load frame {frame_path.name}: {e}[/yellow]")

    if not content:
        return {"error": "No frames could be loaded"}

    content.append({
        "type": "text",
        "text": f"Analyze this sequence of {len(frame_paths)} frames as a video ad and return the forensics JSON."
    })

    try:
        response = client.messages.create(
            model="claude-opus-4-6",
            max_tokens=2048,
            system=VIDEO_FORENSICS_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": content}]
        )

        raw = response.content[0].text.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]

        result = json.loads(raw.strip())
        result["_meta"] = {
            "frame_count": len(frame_paths),
            "first_frame": str(frame_paths[0]),
            "last_frame": str(frame_paths[-1]),
        }
        return result

    except Exception as e:
        return {"error": str(e), "_meta": {"frame_count": len(frame_paths)}}


def run_video_forensics(
    video_inputs: list[str | Path],
    output_dir: str | Path = OUTPUT_DIR,
    frames_from_manifest: bool = False,
) -> dict[str, Any]:
    """
    Run video forensics on frame sequences.

    Args:
        video_inputs: List of frame directories, or manifest JSON paths
        output_dir: Directory to save output
        frames_from_manifest: If True, treat inputs as frame_manifest.json paths

    Returns:
        Video forensics batch results
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    client = anthropic.Anthropic()
    results = []
    errors = []

    console.print(f"[cyan]Running video forensics on {len(video_inputs)} video sets...[/cyan]")

    for video_input in video_inputs:
        video_input = Path(video_input)

        # Load frame paths
        if frames_from_manifest or video_input.name == "frame_manifest.json":
            with open(video_input) as f:
                manifest = json.load(f)
            frame_paths = [Path(f["local_path"]) for f in manifest.get("frames", [])]
            video_name = Path(manifest.get("video", "unknown")).stem
        elif video_input.is_dir():
            frame_paths = sorted(video_input.glob("*.jpg")) + sorted(video_input.glob("*.png"))
            video_name = video_input.name
        else:
            console.print(f"[red]Cannot process: {video_input}[/red]")
            continue

        if not frame_paths:
            console.print(f"[yellow]No frames found for {video_name}[/yellow]")
            continue

        console.print(f"[dim]Analyzing {len(frame_paths)} frames from {video_name}...[/dim]")

        result = analyze_frame_sequence(frame_paths, client)

        if "error" in result:
            errors.append({"video": video_name, **result})
            console.print(f"[red]  ✗ {video_name}: {result['error']}[/red]")
        else:
            result["video_name"] = video_name
            results.append(result)

            out_file = output_dir / f"{video_name}_video_forensics.json"
            with open(out_file, "w") as f:
                json.dump(result, f, indent=2)
            console.print(f"[green]  ✓ {video_name}[/green]")

    batch = {
        "total": len(video_inputs),
        "analyzed": len(results),
        "errors": len(errors),
        "results": results,
        "error_details": errors
    }

    batch_path = output_dir / "video_forensics_batch.json"
    with open(batch_path, "w") as f:
        json.dump(batch, f, indent=2)

    console.print(f"[green]✓ Video forensics complete: {len(results)}/{len(video_inputs)}[/green]")
    return batch


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Video forensics — analyze video frame sequences")
    parser.add_argument("inputs", nargs="+", help="Frame directories or manifest JSON files")
    parser.add_argument("--output-dir", "-o", default=str(OUTPUT_DIR))
    parser.add_argument("--from-manifest", action="store_true")
    args = parser.parse_args()

    run_video_forensics(
        video_inputs=args.inputs,
        output_dir=args.output_dir,
        frames_from_manifest=args.from_manifest,
    )
