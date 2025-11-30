from flask import Blueprint, jsonify, render_template, request, send_file
from pydub import AudioSegment
import tempfile
import os
import uuid

mixer_bp = Blueprint("token_mixer", __name__, url_prefix="/mixer")

@mixer_bp.route("/", methods=["GET"])
def mixer_page():
    return render_template("token-mixer.html")

@mixer_bp.route("/api/mix", methods=["POST"])
def mix_tracks():
    voice = request.files.get("voice")
    beat = request.files.get("beat")
    fx = request.files.get("fx")

    if not any([voice, beat, fx]):
        return jsonify({"status": "error", "message": "No audio files uploaded"}), 400

    mixed = None
    for audio_file in [beat, voice, fx]:
        if audio_file:
            audio = AudioSegment.from_file(audio_file)
            mixed = audio if mixed is None else mixed.overlay(audio)

    output_path = os.path.join("static", "mixed")
    os.makedirs(output_path, exist_ok=True)
    filename = f"{uuid.uuid4().hex}_mix.mp3"
    file_path = os.path.join(output_path, filename)
    mixed.export(file_path, format="mp3")

    return jsonify({
        "status": "success",
        "message": "Mix successful",
        "file_url": f"/static/mixed/{filename}"
    })

@mixer_bp.route("/api/download/<filename>")
def download_mix(filename):
    return send_file(os.path.join("static", "mixed", filename), as_attachment=True)
