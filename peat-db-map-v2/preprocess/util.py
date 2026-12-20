"""Helpers shared by the preprocess modules."""

from pathlib import Path


def size_text(path: Path) -> str:
    """Return the size of a file, or the total of files in a directory."""
    if path.is_dir():
        size = sum(p.stat().st_size for p in path.rglob("*") if p.is_file())
    else:
        size = path.stat().st_size
    if size < 1_000_000:
        return f"{size / 1_000:,.1f} KB"
    return f"{size / 1_000_000:,.1f} MB"
