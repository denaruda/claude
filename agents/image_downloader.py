"""
Image Downloader Agent — Bulk Image Collection

Downloads images in bulk from:
- Direct URLs
- Local directories
- Simple URL lists from text files

Handles deduplication and format normalization.
"""

import hashlib
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

import requests
from rich.console import Console
from rich.progress import Progress, BarColumn, TextColumn, TimeRemainingColumn

console = Console()

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}
OUTPUT_DIR = Path("outputs/images")


def get_image_hash(path: Path) -> str:
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def download_image(url: str, output_dir: Path, session: requests.Session) -> dict:
    """Download a single image and return a manifest entry."""
    try:
        parsed = urlparse(url)
        filename = Path(parsed.path).name or "image"

        # Ensure valid extension
        ext = Path(filename).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            ext = ".jpg"
            filename = f"{filename}{ext}"

        # Sanitize filename
        filename = re.sub(r'[^\w\-.]', '_', filename)
        output_path = output_dir / filename

        # Handle duplicates
        counter = 1
        stem = output_path.stem
        while output_path.exists():
            output_path = output_dir / f"{stem}_{counter}{ext}"
            counter += 1

        headers = {"User-Agent": "Mozilla/5.0 (compatible; AIAgentBot/1.0)"}
        response = session.get(url, headers=headers, timeout=30, stream=True)
        response.raise_for_status()

        with open(output_path, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                f.write(chunk)

        return {
            "status": "success",
            "url": url,
            "local_path": str(output_path),
            "filename": output_path.name,
            "size_bytes": output_path.stat().st_size,
            "hash": get_image_hash(output_path)
        }

    except Exception as e:
        return {
            "status": "failed",
            "url": url,
            "error": str(e)
        }


def run_image_downloader(
    urls: list[str] | None = None,
    url_file: str | None = None,
    output_dir: str | Path = OUTPUT_DIR,
    deduplicate: bool = True,
) -> dict:
    """
    Download images from a list of URLs or a text file of URLs.

    Args:
        urls: List of image URLs to download
        url_file: Path to a text file with one URL per line
        output_dir: Directory to save images
        deduplicate: Remove duplicate images by hash

    Returns:
        Download manifest dict
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Collect URLs
    all_urls = list(urls or [])
    if url_file:
        with open(url_file) as f:
            all_urls += [line.strip() for line in f if line.strip() and not line.startswith("#")]

    if not all_urls:
        console.print("[red]No URLs provided.[/red]")
        return {"status": "error", "message": "No URLs provided", "downloaded": []}

    console.print(f"[cyan]Downloading {len(all_urls)} images to {output_dir}[/cyan]")

    manifest = {
        "total": len(all_urls),
        "downloaded": [],
        "failed": [],
        "duplicates_removed": 0
    }

    seen_hashes: set[str] = set()

    with requests.Session() as session:
        with Progress(
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("{task.completed}/{task.total}"),
            TimeRemainingColumn(),
            console=console
        ) as progress:
            task = progress.add_task("Downloading...", total=len(all_urls))

            for url in all_urls:
                result = download_image(url, output_dir, session)

                if result["status"] == "success":
                    if deduplicate and result["hash"] in seen_hashes:
                        # Remove duplicate
                        Path(result["local_path"]).unlink(missing_ok=True)
                        manifest["duplicates_removed"] += 1
                    else:
                        seen_hashes.add(result.get("hash", ""))
                        manifest["downloaded"].append(result)
                else:
                    manifest["failed"].append(result)

                progress.advance(task)

    # Save manifest
    manifest_path = output_dir / "download_manifest.json"
    with open(manifest_path, "w") as f:
        json.dump(manifest, f, indent=2)

    console.print(f"[green]✓ Downloaded: {len(manifest['downloaded'])}[/green]")
    console.print(f"[yellow]✗ Failed: {len(manifest['failed'])}[/yellow]")
    if manifest["duplicates_removed"]:
        console.print(f"[dim]Duplicates removed: {manifest['duplicates_removed']}[/dim]")
    console.print(f"[dim]Manifest saved: {manifest_path}[/dim]")

    return manifest


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Bulk image downloader")
    parser.add_argument("urls", nargs="*", help="Image URLs to download")
    parser.add_argument("--url-file", "-f", help="Text file with one URL per line")
    parser.add_argument("--output-dir", "-o", default=str(OUTPUT_DIR), help="Output directory")
    parser.add_argument("--no-dedup", action="store_true", help="Disable deduplication")
    args = parser.parse_args()

    run_image_downloader(
        urls=args.urls or None,
        url_file=args.url_file,
        output_dir=args.output_dir,
        deduplicate=not args.no_dedup,
    )
