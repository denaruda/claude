"""
Video Frame Extractor Agent — Pulls frames from videos

Extracts keyframes at:
- Fixed intervals (every N seconds)
- Scene change detection
- First/last/middle frames
"""

import json
import sys
from pathlib import Path

from rich.console import Console
from rich.progress import Progress, BarColumn, TextColumn

console = Console()

OUTPUT_DIR = Path("outputs/frames")


def extract_frames(
    video_path: str | Path,
    output_dir: str | Path = OUTPUT_DIR,
    mode: str = "interval",
    interval_seconds: float = 1.0,
    scene_threshold: float = 30.0,
    max_frames: int = 100,
) -> dict:
    """
    Extract frames from a video file.

    Args:
        video_path: Path to the video file
        output_dir: Directory to save extracted frames
        mode: 'interval' (every N seconds) or 'scene' (scene changes)
        interval_seconds: Seconds between frames (for interval mode)
        scene_threshold: Scene change sensitivity 0-100 (for scene mode)
        max_frames: Maximum number of frames to extract

    Returns:
        Frame manifest dict
    """
    try:
        import cv2
    except ImportError:
        console.print("[red]opencv-python-headless required: pip install opencv-python-headless[/red]")
        return {"status": "error", "message": "opencv not installed"}

    video_path = Path(video_path)
    output_dir = Path(output_dir) / video_path.stem
    output_dir.mkdir(parents=True, exist_ok=True)

    if not video_path.exists():
        return {"status": "error", "message": f"Video not found: {video_path}"}

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return {"status": "error", "message": f"Cannot open video: {video_path}"}

    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration_seconds = total_frames / fps if fps > 0 else 0

    console.print(f"[cyan]Video: {video_path.name}[/cyan]")
    console.print(f"[dim]FPS: {fps:.1f} | Frames: {total_frames} | Duration: {duration_seconds:.1f}s[/dim]")

    manifest = {
        "video": str(video_path),
        "fps": fps,
        "total_video_frames": total_frames,
        "duration_seconds": duration_seconds,
        "mode": mode,
        "frames": []
    }

    extracted = 0
    prev_frame = None

    interval_frames = max(1, int(fps * interval_seconds)) if mode == "interval" else 1

    with Progress(
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        console=console
    ) as progress:
        task = progress.add_task("Extracting frames...", total=total_frames)
        frame_idx = 0

        while extracted < max_frames:
            ret, frame = cap.read()
            if not ret:
                break

            should_save = False

            if mode == "interval":
                should_save = (frame_idx % interval_frames == 0)

            elif mode == "scene" and prev_frame is not None:
                # Simple scene change: mean absolute difference
                import numpy as np
                diff = np.mean(np.abs(frame.astype(float) - prev_frame.astype(float)))
                should_save = diff > scene_threshold
                if frame_idx == 0:
                    should_save = True  # Always save first frame

            elif mode == "scene" and prev_frame is None:
                should_save = True  # First frame

            if should_save:
                timestamp = frame_idx / fps if fps > 0 else 0
                frame_filename = f"frame_{frame_idx:06d}_{timestamp:.2f}s.jpg"
                frame_path = output_dir / frame_filename
                cv2.imwrite(str(frame_path), frame)

                manifest["frames"].append({
                    "frame_index": frame_idx,
                    "timestamp_seconds": round(timestamp, 3),
                    "filename": frame_filename,
                    "local_path": str(frame_path)
                })
                extracted += 1

            prev_frame = frame.copy() if mode == "scene" else None
            frame_idx += 1
            progress.advance(task)

    cap.release()

    manifest["extracted_count"] = extracted
    manifest_path = output_dir / "frame_manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    console.print(f"[green]✓ Extracted {extracted} frames to {output_dir}[/green]")
    console.print(f"[dim]Manifest: {manifest_path}[/dim]")

    return manifest


def batch_extract(video_dir: str | Path, **kwargs) -> list[dict]:
    """Extract frames from all videos in a directory."""
    video_dir = Path(video_dir)
    video_extensions = {".mp4", ".mov", ".avi", ".mkv", ".webm"}
    videos = [f for f in video_dir.iterdir() if f.suffix.lower() in video_extensions]

    console.print(f"[cyan]Found {len(videos)} videos in {video_dir}[/cyan]")
    return [extract_frames(v, **kwargs) for v in videos]


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Video frame extractor")
    parser.add_argument("video", help="Video file or directory")
    parser.add_argument("--output-dir", "-o", default=str(OUTPUT_DIR))
    parser.add_argument("--mode", choices=["interval", "scene"], default="interval")
    parser.add_argument("--interval", type=float, default=1.0, help="Seconds between frames")
    parser.add_argument("--scene-threshold", type=float, default=30.0)
    parser.add_argument("--max-frames", type=int, default=100)
    parser.add_argument("--batch", action="store_true", help="Process entire directory")
    args = parser.parse_args()

    if args.batch:
        batch_extract(
            args.video,
            output_dir=args.output_dir,
            mode=args.mode,
            interval_seconds=args.interval,
            scene_threshold=args.scene_threshold,
            max_frames=args.max_frames,
        )
    else:
        extract_frames(
            args.video,
            output_dir=args.output_dir,
            mode=args.mode,
            interval_seconds=args.interval,
            scene_threshold=args.scene_threshold,
            max_frames=args.max_frames,
        )
