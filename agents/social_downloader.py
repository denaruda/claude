"""
Social Downloader Agent — IG/YT/TT Downloader

Downloads videos and images from:
- Instagram
- YouTube
- TikTok

Uses yt-dlp for broad platform support.
"""

import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

console = Console()

OUTPUT_DIR = Path("outputs/social")


def detect_platform(url: str) -> str:
    """Detect the platform from a URL."""
    domain = urlparse(url).netloc.lower()
    if "instagram.com" in domain or "instagr.am" in domain:
        return "instagram"
    elif "youtube.com" in domain or "youtu.be" in domain:
        return "youtube"
    elif "tiktok.com" in domain:
        return "tiktok"
    else:
        return "unknown"


def download_social(
    url: str,
    output_dir: str | Path = OUTPUT_DIR,
    quality: str = "best",
    extract_audio: bool = False,
    metadata_only: bool = False,
) -> dict:
    """
    Download media from a social platform URL.

    Args:
        url: Social media URL
        output_dir: Directory to save downloaded media
        quality: Quality preference ('best', 'worst', '720p', '1080p')
        extract_audio: Extract audio only
        metadata_only: Only fetch metadata, don't download

    Returns:
        Download result dict
    """
    try:
        import yt_dlp
    except ImportError:
        console.print("[red]yt-dlp required: pip install yt-dlp[/red]")
        return {"status": "error", "message": "yt-dlp not installed"}

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    platform = detect_platform(url)
    console.print(f"[cyan]Platform: {platform.upper()} | URL: {url[:60]}...[/cyan]")

    # Quality format mapping
    quality_formats = {
        "best": "bestvideo+bestaudio/best",
        "worst": "worstvideo+worstaudio/worst",
        "720p": "bestvideo[height<=720]+bestaudio/best[height<=720]",
        "1080p": "bestvideo[height<=1080]+bestaudio/best[height<=1080]",
    }
    format_spec = quality_formats.get(quality, quality_formats["best"])

    ydl_opts = {
        "outtmpl": str(output_dir / "%(uploader)s_%(id)s.%(ext)s"),
        "format": format_spec,
        "quiet": True,
        "no_warnings": False,
        "extract_flat": metadata_only,
        "writeinfojson": True,
        "writethumbnail": True,
    }

    if extract_audio:
        ydl_opts["postprocessors"] = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
        }]

    result = {
        "status": "pending",
        "url": url,
        "platform": platform,
        "files": []
    }

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                console=console,
                transient=True
            ) as progress:
                progress.add_task(f"Downloading from {platform}...", total=None)
                info = ydl.extract_info(url, download=not metadata_only)

            if info:
                result["status"] = "success"
                result["metadata"] = {
                    "id": info.get("id"),
                    "title": info.get("title"),
                    "uploader": info.get("uploader"),
                    "duration": info.get("duration"),
                    "view_count": info.get("view_count"),
                    "like_count": info.get("like_count"),
                    "upload_date": info.get("upload_date"),
                    "description": (info.get("description") or "")[:500],
                }

                if not metadata_only:
                    # Find downloaded files
                    for f in output_dir.iterdir():
                        if info.get("id", "") in f.name:
                            result["files"].append({
                                "path": str(f),
                                "filename": f.name,
                                "size_bytes": f.stat().st_size
                            })

    except Exception as e:
        result["status"] = "failed"
        result["error"] = str(e)
        console.print(f"[red]Download failed: {e}[/red]")

    if result["status"] == "success":
        console.print(f"[green]✓ Downloaded: {result['metadata'].get('title', 'Unknown')}[/green]")
        for f in result["files"]:
            console.print(f"  [dim]{f['filename']} ({f['size_bytes']:,} bytes)[/dim]")

    return result


def batch_download(urls: list[str], output_dir: str | Path = OUTPUT_DIR, **kwargs) -> dict:
    """Download multiple URLs and return a batch manifest."""
    output_dir = Path(output_dir)
    manifest = {
        "total": len(urls),
        "results": [],
        "succeeded": 0,
        "failed": 0
    }

    for url in urls:
        result = download_social(url, output_dir=output_dir, **kwargs)
        manifest["results"].append(result)
        if result["status"] == "success":
            manifest["succeeded"] += 1
        else:
            manifest["failed"] += 1

    manifest_path = output_dir / "download_manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    console.print(f"\n[green]Batch complete: {manifest['succeeded']}/{manifest['total']} succeeded[/green]")
    return manifest


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Social media downloader (IG/YT/TT)")
    parser.add_argument("urls", nargs="+", help="Social media URLs")
    parser.add_argument("--output-dir", "-o", default=str(OUTPUT_DIR))
    parser.add_argument("--quality", "-q", default="best", choices=["best", "worst", "720p", "1080p"])
    parser.add_argument("--audio-only", action="store_true")
    parser.add_argument("--metadata-only", action="store_true")
    args = parser.parse_args()

    if len(args.urls) == 1:
        download_social(
            args.urls[0],
            output_dir=args.output_dir,
            quality=args.quality,
            extract_audio=args.audio_only,
            metadata_only=args.metadata_only,
        )
    else:
        batch_download(
            args.urls,
            output_dir=args.output_dir,
            quality=args.quality,
            extract_audio=args.audio_only,
        )
