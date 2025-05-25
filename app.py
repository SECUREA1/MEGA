import os
import threading
from flask import Flask, render_template, jsonify, request
from flask_cors import CORS
from flask_socketio import SocketIO

# ────────────── Initialize Flask app ──────────────
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev_key")
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="eventlet")

# ────────────── Register Voice Changer ──────────────
try:
    from voice_changer.routes import voice_bp, register_socketio
    register_socketio(socketio)
    app.register_blueprint(voice_bp)
except ImportError as e:
    raise ImportError("Missing voice_changer/routes.py or __init__.py") from e

# ────────────── Register Token Mixer ──────────────
try:
    from token_mixer import mixer_bp
    app.register_blueprint(mixer_bp)
except ImportError as e:
    raise ImportError("Missing token_mixer/__init__.py or mixer_bp") from e

# ────────────── Register NFT Viewer ──────────────
try:
    from nft import nft_bp
    app.register_blueprint(nft_bp)
except ImportError as e:
    raise ImportError("Missing nft/__init__.py or nft_bp") from e

# ────────────── Optional Local Audio Sandbox ──────────────
AUDIO_LOCAL = os.getenv("AUDIO_MODEL_LOCAL", "0") == "1"
if AUDIO_LOCAL:
    try:
        import sounddevice as sd
        import numpy as np
    except ImportError:
        AUDIO_LOCAL = False

if AUDIO_LOCAL:
    fs, block, channels = 44100, 1024, 1

    class _P:
        rec, buf, evt = False, [], threading.Event()

    _p, _t, _lock = _P(), None, threading.Lock()

    def _mic_cb(indata, outdata, frames, *_):
        pcm = indata[:, 0].copy()
        if _p.rec:
            with _lock:
                _p.buf.append(pcm.copy())
        outdata[:] = pcm.reshape(-1, channels)

    def _mic_worker():
        with sd.Stream(channels=channels, samplerate=fs, blocksize=block, callback=_mic_cb):
            while not _p.evt.is_set():
                sd.sleep(100)

    @app.route("/api/start", methods=["POST"])
    def api_start():
        global _t
        if _t and _t.is_alive():
            return jsonify(status="already running")
        _p.evt.clear()
        _t = threading.Thread(target=_mic_worker, daemon=True)
        _t.start()
        return jsonify(status="started")

    @app.route("/api/stop", methods=["POST"])
    def api_stop():
        _p.evt.set()
        return jsonify(status="stopped")

    @app.route("/api/record", methods=["POST"])
    def api_record():
        action = request.json.get("action")
        if action == "start":
            with _lock:
                _p.buf = []
            _p.rec = True
            return jsonify(status="recording")
        if action == "stop":
            _p.rec = False
            return jsonify(status="stopped")
        return jsonify(error="invalid action"), 400

    @app.route("/api/playback", methods=["GET"])
    def api_play():
        with _lock:
            if not _p.buf:
                return jsonify(status="no audio")
            data = np.concatenate(_p.buf)

        def _out(outdata, frames, *_):
            nonlocal data
            chunk, data = data[:frames], data[frames:]
            outdata[: len(chunk)] = chunk.reshape(-1, channels)
            if len(data) == 0:
                raise sd.CallbackStop()

        with sd.OutputStream(channels=channels, samplerate=fs, callback=_out):
            sd.sleep(int(len(data) / fs * 1000) + 100)
        return jsonify(status="played")
else:
    def _not_avail():
        return jsonify(error="Audio features not available"), 501

    app.add_url_rule("/api/start", view_func=_not_avail, methods=["POST"])
    app.add_url_rule("/api/stop", view_func=_not_avail, methods=["POST"])
    app.add_url_rule("/api/record", view_func=_not_avail, methods=["POST"])
    app.add_url_rule("/api/playback", view_func=_not_avail, methods=["GET"])

# ────────────── HTML Pages ──────────────
DAPPS = [
    ("Voice Changer", "Real-time voice effects", "/voice-changer"),
    ("Quest Board", "Earn tokens via blockchain quests", "/quest-board"),
    ("NFT Viewer", "Connect your wallet to view NFTs", "/nft-viewer"),
    ("Marketplace", "Buy & sell NFTs or assets", "/marketplace"),
    ("Token Mixer", "Blend tokens to create new assets", "/token-mixer"),
]

@app.route("/")
def home():
    return render_template("index.html", dapps=[dict(title=t, description=d, route=r) for t, d, r in DAPPS])

@app.route("/voice-changer")
def page_voice(): return render_template("voice-changer.html")

@app.route("/quest-board")
def page_quest(): return render_template("quest-board.html")

@app.route("/nft-viewer")
def page_nft(): return render_template("nft-viewer.html")

@app.route("/marketplace")
def page_market(): return render_template("marketplace.html")

@app.route("/token-mixer")
def page_mixer(): return render_template("token-mixer.html")

# ────────────── Main ──────────────
if __name__ == "__main__":
    if app.secret_key == "dev_key":
        print("⚠  Using development secret key – set SECRET_KEY for production.")
    socketio.run(app, host="0.0.0.0", port=5000, debug=True)
