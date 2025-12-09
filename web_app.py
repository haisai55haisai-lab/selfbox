#!/usr/bin/env python3
"""
Selfbox Web UI - Modern web interface for Selfbox
"""

import json
import os
import shutil
import signal
from datetime import datetime
from pathlib import Path
from typing import Optional

import yaml
from flask import Flask, render_template, request, jsonify, send_from_directory, session
from openai import OpenAI

# Import from selfbox.py
import sys
sys.path.insert(0, str(Path(__file__).parent))
from selfbox import Config, IDGenerator, ExperienceLogger

app = Flask(__name__,
            static_folder='web/static',
            template_folder='web/templates')

# Secret key for session
app.secret_key = os.environ.get('SECRET_KEY', 'selfbox-secret-key-change-in-production')

# File upload configuration
UPLOAD_FOLDER = Path(__file__).parent / 'uploads'
UPLOAD_FOLDER.mkdir(exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB max

config = Config()

# Initialize OpenAI client (from environment variable)
global_openai_client = None
openai_api_key = os.environ.get('OPENAI_API_KEY')
if openai_api_key:
    global_openai_client = OpenAI(api_key=openai_api_key)


@app.route('/')
def index():
    """Home dashboard"""
    return render_template('index.html')


@app.route('/new/<entry_type>')
def new_entry(entry_type):
    """Entry creation page"""
    valid_types = ['self-talk', 'image-reaction', 'music-reaction', 'text-reaction']
    if entry_type not in valid_types:
        return "Invalid entry type", 404
    return render_template('new_entry.html', entry_type=entry_type)


@app.route('/timeline')
def timeline():
    """Timeline/list view"""
    return render_template('timeline.html')


@app.route('/entry/<entry_id>')
def view_entry(entry_id):
    """View single entry detail"""
    logger = ExperienceLogger(config)
    entries = logger.read_all()
    entry = next((e for e in entries if e['id'] == entry_id), None)

    if not entry:
        return "Entry not found", 404

    # Read markdown content
    source_file = config.root_dir / entry['source_file']
    content = ""
    if source_file.exists():
        with open(source_file, 'r', encoding='utf-8') as f:
            content = f.read()

    return render_template('view_entry.html', entry=entry, content=content)


# API Endpoints

@app.route('/api/entries', methods=['GET'])
def api_list_entries():
    """List all entries with optional filtering"""
    logger = ExperienceLogger(config)
    entries = logger.read_all()

    # Filters
    tag = request.args.get('tag')
    kind = request.args.get('kind')
    limit = request.args.get('limit', type=int)

    if tag:
        entries = [e for e in entries if tag in e.get('tags', [])]

    if kind:
        entries = [e for e in entries if e.get('kind') == kind]

    # Sort by timestamp (newest first)
    entries.sort(key=lambda e: e.get('ts', ''), reverse=True)

    if limit:
        entries = entries[:limit]

    return jsonify(entries)


@app.route('/api/stats', methods=['GET'])
def api_stats():
    """Get statistics about entries"""
    logger = ExperienceLogger(config)
    entries = logger.read_all()

    stats = {
        'total': len(entries),
        'by_kind': {},
        'by_valence': {},
        'recent_tags': []
    }

    # Count by kind
    for entry in entries:
        kind = entry.get('kind', 'unknown')
        stats['by_kind'][kind] = stats['by_kind'].get(kind, 0) + 1

    # Count by valence
    for entry in entries:
        valence = entry.get('valence', 'unknown')
        stats['by_valence'][valence] = stats['by_valence'].get(valence, 0) + 1

    # Recent tags (last 20 entries)
    recent_entries = sorted(entries, key=lambda e: e.get('ts', ''), reverse=True)[:20]
    tag_count = {}
    for entry in recent_entries:
        for tag in entry.get('tags', []):
            tag_count[tag] = tag_count.get(tag, 0) + 1

    stats['recent_tags'] = sorted(tag_count.items(), key=lambda x: x[1], reverse=True)[:10]

    return jsonify(stats)


@app.route('/api/upload', methods=['POST'])
def api_upload():
    """Handle file uploads"""
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    # Save to upload folder
    filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}"
    filepath = UPLOAD_FOLDER / filename
    file.save(filepath)

    return jsonify({
        'success': True,
        'filename': filename,
        'path': str(filepath)
    })


@app.route('/api/transcribe', methods=['POST'])
def api_transcribe():
    """Transcribe audio file using Whisper API"""
    # Try session API key first, then global
    api_key = session.get('openai_api_key') or (global_openai_client.api_key if global_openai_client else None)

    if not api_key:
        return jsonify({
            'error': 'OpenAI APIキーが設定されていません。設定ページでAPIキーを入力してください。'
        }), 400

    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400

    temp_filepath = None
    try:
        # Save temporarily
        temp_filename = f"temp_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{file.filename}"
        temp_filepath = UPLOAD_FOLDER / temp_filename
        file.save(temp_filepath)

        # Create client with appropriate API key
        client = OpenAI(api_key=api_key)

        # Transcribe using Whisper API
        with open(temp_filepath, 'rb') as audio_file:
            transcript = client.audio.transcriptions.create(
                model="whisper-1",
                file=audio_file,
                language="ja"  # Japanese language
            )

        # Clean up temp file
        temp_filepath.unlink()

        return jsonify({
            'success': True,
            'text': transcript.text
        })

    except Exception as e:
        # Clean up on error
        if temp_filepath and temp_filepath.exists():
            temp_filepath.unlink()

        return jsonify({
            'error': f'文字起こしに失敗しました: {str(e)}'
        }), 500


@app.route('/api/create', methods=['POST'])
def api_create_entry():
    """Create a new entry"""
    data = request.json

    entry_type = data.get('type')
    text_content = data.get('text', '')
    tags = data.get('tags', [])
    timestamp = parse_timestamp(data.get('date'))

    if entry_type == 'self-talk':
        return _api_create_self_talk(data, timestamp, text_content, tags)
    elif entry_type == 'image-reaction':
        return _api_create_image_reaction(data, timestamp, text_content, tags)
    elif entry_type == 'music-reaction':
        return _api_create_music_reaction(data, timestamp, text_content, tags)
    elif entry_type == 'text-reaction':
        return _api_create_text_reaction(data, timestamp, text_content, tags)
    else:
        return jsonify({'error': 'Invalid entry type'}), 400


def parse_timestamp(date_str: Optional[str]) -> datetime:
    """Parse timestamp string or return current time"""
    if date_str:
        return datetime.fromisoformat(date_str)
    return datetime.now()


def _api_create_self_talk(data, timestamp, text_content, tags):
    """Create self-talk entry via API"""
    entry_id = IDGenerator.generate("self_talk", timestamp)

    mood = data.get('mood')
    audio_file = data.get('audio_file')

    # Create markdown file
    md_path = config.get_path(f"media/audio_transcripts/{entry_id}.md")
    md_path.parent.mkdir(parents=True, exist_ok=True)

    front_matter = {
        "id": entry_id,
        "type": "self_talk",
        "date": timestamp.isoformat(),
        "tags": tags,
    }

    if audio_file:
        # Copy audio file
        src = Path(audio_file)
        if src.exists():
            audio_dir = config.get_path("media/audio_raw")
            audio_dir.mkdir(parents=True, exist_ok=True)
            dest = audio_dir / src.name
            shutil.copy2(src, dest)
            front_matter["source_audio"] = f"../audio_raw/{src.name}"

    if mood is not None:
        front_matter["mood"] = mood

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("---\n")
        f.write(yaml.dump(front_matter, allow_unicode=True, sort_keys=False))
        f.write("---\n\n")
        f.write(text_content)

    # Log to experiences.jsonl
    logger = ExperienceLogger(config)
    summary = text_content.split("\n")[0][:100]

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

    return jsonify({'success': True, 'id': entry_id, 'entry': log_entry})


def _api_create_image_reaction(data, timestamp, text_content, tags):
    """Create image-reaction entry via API"""
    entry_id = IDGenerator.generate("image_reaction", timestamp)

    image_file = data.get('image_file')
    valence = data.get('valence', 'unknown')
    intensity = data.get('intensity')

    if not image_file:
        return jsonify({'error': 'image_file is required'}), 400

    # Copy image file
    src = Path(image_file)
    if not src.exists():
        return jsonify({'error': 'Image file not found'}), 400

    image_dir = config.get_path("media/images")
    image_dir.mkdir(parents=True, exist_ok=True)
    dest = image_dir / src.name
    shutil.copy2(src, dest)
    image_ref = f"images/{src.name}"

    # Create markdown file
    md_path = config.get_path(f"reactions/{entry_id}.md")
    md_path.parent.mkdir(parents=True, exist_ok=True)

    front_matter = {
        "id": entry_id,
        "type": "image_reaction",
        "image_file": f"../media/{image_ref}",
        "date": timestamp.isoformat(),
        "tags": tags,
        "valence": valence
    }

    if intensity is not None:
        front_matter["intensity"] = intensity

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("---\n")
        f.write(yaml.dump(front_matter, allow_unicode=True, sort_keys=False))
        f.write("---\n\n")
        f.write("## どんな画像か（自分なりの説明）\n\n")
        f.write(text_content)
        f.write("\n\n## 感じたこと・解釈\n\n")
        f.write("\n\n## なぜ自分に響いた／嫌だったと思うか\n\n")

    # Log to experiences.jsonl
    logger = ExperienceLogger(config)
    summary = text_content.split("\n")[0][:100]

    log_entry = {
        "id": entry_id,
        "kind": "image_reaction",
        "ts": timestamp.isoformat(),
        "tags": tags,
        "valence": valence,
        "intensity": intensity,
        "summary": summary,
        "source_file": str(md_path.relative_to(config.root_dir)),
        "media_file": f"media/{image_ref}"
    }

    logger.append(log_entry)

    return jsonify({'success': True, 'id': entry_id, 'entry': log_entry})


def _api_create_music_reaction(data, timestamp, text_content, tags):
    """Create music-reaction entry via API"""
    entry_id = IDGenerator.generate("music_reaction", timestamp)

    music_title = data.get('music_title', '')
    music_artist = data.get('music_artist', '')
    music_url = data.get('music_url', '')
    valence = data.get('valence', 'unknown')
    intensity = data.get('intensity')

    # Create markdown file
    md_path = config.get_path(f"reactions/{entry_id}.md")
    md_path.parent.mkdir(parents=True, exist_ok=True)

    front_matter = {
        "id": entry_id,
        "type": "music_reaction",
        "date": timestamp.isoformat(),
        "music": {
            "title": music_title,
            "artist": music_artist,
            "url": music_url
        },
        "tags": tags,
        "valence": valence
    }

    if intensity is not None:
        front_matter["intensity"] = intensity

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("---\n")
        f.write(yaml.dump(front_matter, allow_unicode=True, sort_keys=False))
        f.write("---\n\n")
        f.write("## 感じたこと\n\n")
        f.write(text_content)
        f.write("\n\n## なぜこの曲が刺さったか\n\n")

    # Log to experiences.jsonl
    logger = ExperienceLogger(config)
    summary = text_content.split("\n")[0][:100]

    log_entry = {
        "id": entry_id,
        "kind": "music_reaction",
        "ts": timestamp.isoformat(),
        "tags": tags,
        "valence": valence,
        "intensity": intensity,
        "summary": summary,
        "source_file": str(md_path.relative_to(config.root_dir)),
        "music_title": music_title
    }

    logger.append(log_entry)

    return jsonify({'success': True, 'id': entry_id, 'entry': log_entry})


def _api_create_text_reaction(data, timestamp, text_content, tags):
    """Create text-reaction entry via API"""
    entry_id = IDGenerator.generate("text_reaction", timestamp)

    source_title = data.get('source_title', '')
    source_author = data.get('source_author', '')
    source_url = data.get('source_url', '')
    valence = data.get('valence', 'unknown')
    intensity = data.get('intensity')

    # Create markdown file
    md_path = config.get_path(f"reactions/{entry_id}.md")
    md_path.parent.mkdir(parents=True, exist_ok=True)

    front_matter = {
        "id": entry_id,
        "type": "text_reaction",
        "date": timestamp.isoformat(),
        "source": {
            "title": source_title,
            "author": source_author,
            "url": source_url
        },
        "tags": tags,
        "valence": valence
    }

    if intensity is not None:
        front_matter["intensity"] = intensity

    with open(md_path, "w", encoding="utf-8") as f:
        f.write("---\n")
        f.write(yaml.dump(front_matter, allow_unicode=True, sort_keys=False))
        f.write("---\n\n")
        f.write("## 刺さった／引っかかった部分（短い引用）\n\n")
        f.write("\n\n## 自分なりの要約\n\n")
        f.write("\n\n## 自分の反応\n\n")
        f.write(text_content)

    # Log to experiences.jsonl
    logger = ExperienceLogger(config)
    summary = text_content.split("\n")[0][:100]

    log_entry = {
        "id": entry_id,
        "kind": "text_reaction",
        "ts": timestamp.isoformat(),
        "tags": tags,
        "valence": valence,
        "intensity": intensity,
        "summary": summary,
        "source_file": str(md_path.relative_to(config.root_dir)),
        "source_title": source_title
    }

    logger.append(log_entry)

    return jsonify({'success': True, 'id': entry_id, 'entry': log_entry})


@app.route('/media/<path:filename>')
def serve_media(filename):
    """Serve media files"""
    media_dir = config.get_path('media')
    return send_from_directory(media_dir, filename)


@app.route('/settings')
def settings():
    """Settings page"""
    return render_template('settings.html')


@app.route('/api/settings/apikey', methods=['POST'])
def api_save_apikey():
    """Save API key to session"""
    data = request.json
    api_key = data.get('api_key', '').strip()

    if api_key:
        session['openai_api_key'] = api_key
        return jsonify({'success': True, 'message': 'APIキーを保存しました'})
    else:
        session.pop('openai_api_key', None)
        return jsonify({'success': True, 'message': 'APIキーを削除しました'})


@app.route('/api/settings/apikey', methods=['GET'])
def api_get_apikey():
    """Check if API key is set"""
    has_session_key = 'openai_api_key' in session
    has_env_key = global_openai_client is not None

    return jsonify({
        'has_key': has_session_key or has_env_key,
        'source': 'session' if has_session_key else ('env' if has_env_key else 'none')
    })


@app.route('/api/shutdown', methods=['POST'])
def api_shutdown():
    """Shutdown the server"""
    print("🛑 Shutting down Selfbox...")
    os.kill(os.getpid(), signal.SIGINT)
    return jsonify({'success': True, 'message': 'サーバーを停止しています...'})


if __name__ == '__main__':
    print("🚀 Starting Selfbox Web UI...")
    print("📍 Open http://localhost:5001 in your browser")
    app.run(debug=True, host='0.0.0.0', port=5001)
