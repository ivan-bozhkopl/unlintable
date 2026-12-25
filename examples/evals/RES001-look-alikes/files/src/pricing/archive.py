"""Compress old price files."""
import subprocess
from pathlib import Path


def compress(price_file: Path) -> Path:
    subprocess.run(["gzip", "--force", str(price_file)], check=True)
    return price_file.with_name(price_file.name + ".gz")
