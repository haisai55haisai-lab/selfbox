#!/usr/bin/env python3
"""
Selfbox CLI - Personal experience and reaction tracker
"""

import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional, List

import typer
import yaml

app = typer.Typer(help="Selfbox - Track your thoughts, reactions, and experiences")


class Config:
    """Configuration manager for Selfbox"""

    def __init__(self, config_path: Path = None):
        if config_path is None:
            config_path = Path(__file__).parent / "selfbox" / "config.yaml"

        self.config_path = config_path
        self.config = self._load_config()
        self.root_dir = Path(self.config.get("root_dir", ".")).resolve()
        if not self.root_dir.is_absolute():
            self.root_dir = (self.config_path.parent / self.root_dir).resolve()
        self.timezone = self.config.get("timezone", "Asia/Tokyo")

    def _load_config(self) -> dict:
        """Load configuration from YAML file"""
        if not self.config_path.exists():
            return {"root_dir": ".", "timezone": "Asia/Tokyo"}

        with open(self.config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f) or {}

    def get_path(self, subpath: str) -> Path:
        """Get absolute path for a subdirectory"""
        return self.root_dir / subpath


class IDGenerator:
    """Generate unique IDs for entries"""

    @staticmethod
    def generate(kind: str, timestamp: datetime) -> str:
        """
        Generate unique ID based on kind and timestamp
        Format: PREFIX + YYYYMMDD + _HHMM + optional sequence
        """
        prefixes = {
            "self_talk": "A",
            "image_reaction": "RIMG",
            "music_reaction": "RMUS",
            "text_reaction": "RTXT",
        }

        prefix = prefixes.get(kind, "X")
        date_str = timestamp.strftime("%Y%m%d")
        time_str = timestamp.strftime("%H%M")

        return f"{prefix}{date_str}_{time_str}"


class ExperienceLogger:
    """Manager for experiences.jsonl log file"""

    def __init__(self, config: Config):
        self.config = config
        self.log_path = config.get_path("logs/experiences.jsonl")

    def append(self, entry: dict):
        """Append an entry to the log file"""
        self.log_path.parent.mkdir(parents=True, exist_ok=True)

        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    def read_all(self) -> List[dict]:
        """Read all entries from the log file"""
        if not self.log_path.exists():
            return []

        entries = []
        with open(self.log_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    entries.append(json.loads(line))

        return entries


def parse_timestamp(date_str: Optional[str]) -> datetime:
    """Parse timestamp string or return current time"""
    if date_str:
        return datetime.fromisoformat(date_str)
    return datetime.now()


def parse_tags(tags_str: Optional[str]) -> List[str]:
    """Parse comma-separated tags"""
    if not tags_str:
        return []
    return [tag.strip() for tag in tags_str.split(",") if tag.strip()]


def copy_or_reference_file(source: Path, dest_dir: Path, copy: bool = True) -> str:
    """Copy file to destination or return relative reference"""
    dest_dir.mkdir(parents=True, exist_ok=True)

    if copy and source.exists():
        dest = dest_dir / source.name
        shutil.copy2(source, dest)
        return str(dest.relative_to(dest_dir.parent))
    else:
        return str(source)


@app.command()
def new(
    type: str = typer.Argument(..., help="Type: self-talk, image-reaction, music-reaction, text-reaction"),
    text_file: Path = typer.Option(..., "--text-file", help="Path to transcript/reaction text file"),
    audio_file: Optional[Path] = typer.Option(None, "--audio-file", help="Path to audio file (for self-talk)"),
    image_file: Optional[Path] = typer.Option(None, "--image-file", help="Path to image file"),
    music_title: Optional[str] = typer.Option(None, "--music-title", help="Music title"),
    music_artist: Optional[str] = typer.Option(None, "--music-artist", help="Music artist"),
    music_url: Optional[str] = typer.Option(None, "--music-url", help="Music URL"),
    source_title: Optional[str] = typer.Option(None, "--source-title", help="Source text title"),
    source_author: Optional[str] = typer.Option(None, "--source-author", help="Source text author"),
    source_url: Optional[str] = typer.Option(None, "--source-url", help="Source text URL"),
    date: Optional[str] = typer.Option(None, "--date", help="ISO8601 timestamp (default: now)"),
    tags: Optional[str] = typer.Option(None, "--tags", help="Comma-separated tags"),
    mood: Optional[int] = typer.Option(None, "--mood", help="Mood level (1-10, for self-talk)"),
    valence: Optional[str] = typer.Option(None, "--valence", help="positive/negative/mixed"),
    intensity: Optional[int] = typer.Option(None, "--intensity", help="Intensity (1-10)"),
):
    """Create a new entry"""

    config = Config()
    timestamp = parse_timestamp(date)
    tag_list = parse_tags(tags)

    # Read text content
    if not text_file.exists():
        typer.echo(f"Error: Text file not found: {text_file}", err=True)
        raise typer.Exit(1)

    with open(text_file, "r", encoding="utf-8") as f:
        text_content = f.read().strip()

    # Route to specific handler based on type
    type_normalized = type.lower().replace("-", "_")

    if type_normalized == "self_talk":
        _create_self_talk(config, timestamp, text_content, audio_file, tag_list, mood)
    elif type_normalized == "image_reaction":
        _create_image_reaction(config, timestamp, text_content, image_file, tag_list, valence, intensity)
    elif type_normalized == "music_reaction":
        _create_music_reaction(config, timestamp, text_content, music_title, music_artist, music_url, tag_list, valence, intensity)
    elif type_normalized == "text_reaction":
        _create_text_reaction(config, timestamp, text_content, source_title, source_author, source_url, tag_list, valence, intensity)
    else:
        typer.echo(f"Error: Unknown type '{type}'. Use: self-talk, image-reaction, music-reaction, text-reaction", err=True)
        raise typer.Exit(1)


def _create_self_talk(
    config: Config,
    timestamp: datetime,
    content: str,
    audio_file: Optional[Path],
    tags: List[str],
    mood: Optional[int]
):
    """Create self-talk entry"""
    entry_id = IDGenerator.generate("self_talk", timestamp)

    # Handle audio file
    audio_ref = ""
    if audio_file and audio_file.exists():
        audio_dir = config.get_path("media/audio_raw")
        audio_ref = copy_or_reference_file(audio_file, audio_dir, copy=True)

    # Create markdown file
    md_path = config.get_path(f"media/audio_transcripts/{entry_id}.md")
    md_path.parent.mkdir(parents=True, exist_ok=True)

    front_matter = {
        "id": entry_id,
        "type": "self_talk",
        "date": timestamp.isoformat(),
        "tags": tags,
    }

    if audio_ref:
        front_matter["source_audio"] = f"../{audio_ref}"
    if mood is not None:
        front_matter["mood"] = mood

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("---\n")
        f.write(yaml.dump(front_matter, allow_unicode=True, sort_keys=False))
        f.write("---\n\n")
        f.write(content)

    # Log to experiences.jsonl
    logger = ExperienceLogger(config)

    # Generate summary (first line or first 100 chars)
    summary = content.split("\n")[0][:100]
    if len(content.split("\n")[0]) > 100:
        summary += "..."

    log_entry = {
        "id": entry_id,
        "kind": "self_talk",
        "ts": timestamp.isoformat(),
        "tags": tags,
        "valence": "mixed",
        "summary": summary,
        "source_file": str(md_path.relative_to(config.root_dir))
    }

    if mood is not None:
        log_entry["mood"] = mood

    logger.append(log_entry)

    typer.echo(f"Created self-talk entry: {entry_id}")
    typer.echo(f"File: {md_path}")


def _create_image_reaction(
    config: Config,
    timestamp: datetime,
    content: str,
    image_file: Optional[Path],
    tags: List[str],
    valence: Optional[str],
    intensity: Optional[int]
):
    """Create image reaction entry"""

    if not image_file or not image_file.exists():
        typer.echo("Error: --image-file is required and must exist", err=True)
        raise typer.Exit(1)

    entry_id = IDGenerator.generate("image_reaction", timestamp)

    # Copy image file
    image_dir = config.get_path("media/images")
    image_ref = copy_or_reference_file(image_file, image_dir, copy=True)

    # Create markdown file
    md_path = config.get_path(f"reactions/{entry_id}.md")
    md_path.parent.mkdir(parents=True, exist_ok=True)

    front_matter = {
        "id": entry_id,
        "type": "image_reaction",
        "image_file": f"../{image_ref}",
        "date": timestamp.isoformat(),
        "tags": tags,
    }

    if valence:
        front_matter["valence"] = valence
    if intensity is not None:
        front_matter["intensity"] = intensity

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("---\n")
        f.write(yaml.dump(front_matter, allow_unicode=True, sort_keys=False))
        f.write("---\n\n")
        f.write("## どんな画像か（自分なりの説明）\n\n")
        f.write(content)
        f.write("\n\n## 感じたこと・解釈\n\n")
        f.write("\n\n## なぜ自分に響いた／嫌だったと思うか\n\n")

    # Log to experiences.jsonl
    logger = ExperienceLogger(config)
    summary = content.split("\n")[0][:100]

    log_entry = {
        "id": entry_id,
        "kind": "image_reaction",
        "ts": timestamp.isoformat(),
        "tags": tags,
        "valence": valence or "unknown",
        "intensity": intensity,
        "summary": summary,
        "source_file": str(md_path.relative_to(config.root_dir)),
        "media_file": image_ref
    }

    logger.append(log_entry)

    typer.echo(f"Created image-reaction entry: {entry_id}")
    typer.echo(f"File: {md_path}")


def _create_music_reaction(
    config: Config,
    timestamp: datetime,
    content: str,
    music_title: Optional[str],
    music_artist: Optional[str],
    music_url: Optional[str],
    tags: List[str],
    valence: Optional[str],
    intensity: Optional[int]
):
    """Create music reaction entry"""

    entry_id = IDGenerator.generate("music_reaction", timestamp)

    # Create markdown file
    md_path = config.get_path(f"reactions/{entry_id}.md")
    md_path.parent.mkdir(parents=True, exist_ok=True)

    front_matter = {
        "id": entry_id,
        "type": "music_reaction",
        "date": timestamp.isoformat(),
        "music": {},
        "tags": tags,
    }

    if music_title:
        front_matter["music"]["title"] = music_title
    if music_artist:
        front_matter["music"]["artist"] = music_artist
    if music_url:
        front_matter["music"]["url"] = music_url

    if valence:
        front_matter["valence"] = valence
    if intensity is not None:
        front_matter["intensity"] = intensity

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("---\n")
        f.write(yaml.dump(front_matter, allow_unicode=True, sort_keys=False))
        f.write("---\n\n")
        f.write("## 感じたこと\n\n")
        f.write(content)
        f.write("\n\n## なぜこの曲が刺さったか\n\n")

    # Log to experiences.jsonl
    logger = ExperienceLogger(config)
    summary = content.split("\n")[0][:100]

    log_entry = {
        "id": entry_id,
        "kind": "music_reaction",
        "ts": timestamp.isoformat(),
        "tags": tags,
        "valence": valence or "unknown",
        "intensity": intensity,
        "summary": summary,
        "source_file": str(md_path.relative_to(config.root_dir))
    }

    if music_title:
        log_entry["music_title"] = music_title

    logger.append(log_entry)

    typer.echo(f"Created music-reaction entry: {entry_id}")
    typer.echo(f"File: {md_path}")


def _create_text_reaction(
    config: Config,
    timestamp: datetime,
    content: str,
    source_title: Optional[str],
    source_author: Optional[str],
    source_url: Optional[str],
    tags: List[str],
    valence: Optional[str],
    intensity: Optional[int]
):
    """Create text reaction entry"""

    entry_id = IDGenerator.generate("text_reaction", timestamp)

    # Create markdown file
    md_path = config.get_path(f"reactions/{entry_id}.md")
    md_path.parent.mkdir(parents=True, exist_ok=True)

    front_matter = {
        "id": entry_id,
        "type": "text_reaction",
        "date": timestamp.isoformat(),
        "source": {},
        "tags": tags,
    }

    if source_title:
        front_matter["source"]["title"] = source_title
    if source_author:
        front_matter["source"]["author"] = source_author
    if source_url:
        front_matter["source"]["url"] = source_url

    if valence:
        front_matter["valence"] = valence
    if intensity is not None:
        front_matter["intensity"] = intensity

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("---\n")
        f.write(yaml.dump(front_matter, allow_unicode=True, sort_keys=False))
        f.write("---\n\n")
        f.write("## 刺さった／引っかかった部分（短い引用）\n\n")
        f.write("\n\n## 自分なりの要約\n\n")
        f.write("\n\n## 自分の反応\n\n")
        f.write(content)

    # Log to experiences.jsonl
    logger = ExperienceLogger(config)
    summary = content.split("\n")[0][:100]

    log_entry = {
        "id": entry_id,
        "kind": "text_reaction",
        "ts": timestamp.isoformat(),
        "tags": tags,
        "valence": valence or "unknown",
        "intensity": intensity,
        "summary": summary,
        "source_file": str(md_path.relative_to(config.root_dir))
    }

    if source_title:
        log_entry["source_title"] = source_title

    logger.append(log_entry)

    typer.echo(f"Created text-reaction entry: {entry_id}")
    typer.echo(f"File: {md_path}")


@app.command()
def list(
    last: Optional[int] = typer.Option(None, "--last", help="Show last N entries"),
    from_date: Optional[str] = typer.Option(None, "--from", help="Filter from date (YYYY-MM-DD)"),
    to_date: Optional[str] = typer.Option(None, "--to", help="Filter to date (YYYY-MM-DD)"),
    tag: Optional[str] = typer.Option(None, "--tag", help="Filter by tag"),
):
    """List recent entries"""

    config = Config()
    logger = ExperienceLogger(config)

    entries = logger.read_all()

    # Apply filters
    if from_date:
        from_dt = datetime.fromisoformat(from_date)
        entries = [e for e in entries if datetime.fromisoformat(e["ts"]) >= from_dt]

    if to_date:
        to_dt = datetime.fromisoformat(to_date)
        entries = [e for e in entries if datetime.fromisoformat(e["ts"]) <= to_dt]

    if tag:
        entries = [e for e in entries if tag in e.get("tags", [])]

    # Sort by timestamp (newest first)
    entries.sort(key=lambda e: e["ts"], reverse=True)

    # Limit results
    if last:
        entries = entries[:last]

    # Display
    if not entries:
        typer.echo("No entries found.")
        return

    for entry in entries:
        ts = datetime.fromisoformat(entry["ts"])
        ts_str = ts.strftime("%Y-%m-%d %H:%M")
        kind = entry["kind"]
        entry_id = entry["id"]
        valence = entry.get("valence", "unknown")
        tags_str = ",".join(entry.get("tags", []))

        typer.echo(f"[{ts_str}] ({kind}) {entry_id}  valence={valence}  tags={tags_str}")


if __name__ == "__main__":
    app()
