"""Installs the Claude skill "make-paper-video", so that Claude Code can make films from any folder:

    python -m paperstage.install_skill                     for you, in every project (~/.claude/skills)
    python -m paperstage.install_skill --to <folder>       into another skills folder, e.g. my-project/.claude/skills

It copies skills/make-paper-video/SKILL.md and writes into the copy where this repository and its Python are. Run it again if
you move the repository. To remove the skill, delete the folder make-paper-video.
"""
import argparse
from pathlib import Path
import sys

from .settings import REPO

SOURCE = REPO / "skills" / "make-paper-video" / "SKILL.md"


def install(folder):
    """Writes the skill into a skills folder; returns the path of the file."""
    if not SOURCE.is_file():
        raise SystemExit(f"{SOURCE} is missing; install paperstage from the cloned repository with python -m pip install -e <repository>")
    text = SOURCE.read_text(encoding="utf-8")
    for key, value in (("paperstage folder", REPO), ("Python", sys.executable)):
        line = f"- {key}: not recorded"
        if text.count(line) != 1: raise SystemExit(f"{SOURCE} has no line {line!r}")
        text = text.replace(line, f"- {key}: `{value}`")
    path = Path(folder).expanduser().resolve() / "make-paper-video" / "SKILL.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


if __name__ == "__main__":
    ap = argparse.ArgumentParser(prog="python -m paperstage.install_skill", description="Installs the Claude skill.")
    ap.add_argument("--to", default="~/.claude/skills", help="skills folder (default: ~/.claude/skills)")
    print("installed", install(ap.parse_args().to))
