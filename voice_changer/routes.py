"""
Blueprint: /voice_changer/*
Handles:  start/stop live stream  •  short recording (0.001-3 s)
          Emits “voice_frame” chunks over Socket.IO to the browser.
"""
import os, queue, time, io, wave, threading
from flask import Blueprint, jsonify, request
import numpy as np

# -------- optional local mic support -----------------------------------
AUDIO_LOCAL = os.getenv("AUDIO_MODEL_LOCAL", "0") == "1"
if AUDIO_LOCAL:
    try:
        import sounddevice as sd
        import librosa
    except ImportError:
        AUDIO_LOCAL = False

voice_bp   = Blueprint("voice_changer", __name__, url_prefix="/voice_changer")
_socketio  = None                      # set from app.py via register_socketio


# ======================  internal stream class  =========================
if AUDIO_LOCAL:
    class VoiceStreamer:
        def __init__(self, sr=44100, block=1024):
            self.sr, self.block = sr, block
            self._q       = queue.Queue()
            self._running = threading.Event()
            self._rec     = False
            self._buf     = []
            self._stream  = None

        # ----------------- DSP helpers -----------------
        @staticmethod
        def _fx(data, sr):
            y = data.astype(np.float32) / 32768.0
            # quick  +2 semitones & slight stretch
            y = librosa.effects.pitch_shift(y, sr, 2)
            y = librosa.effects.time_stretch(y, 1.05)
            return np.clip(y * 32768, -32768, 32767).astype(np.int16)

        def _callback(self, indata, frames, time_, status):
            if status: print("SD-status:", status)
            raw = indata[:, 0].copy()
            self._q.put(raw.tobytes())
            if self._rec:
                self._buf.append(raw.tobytes())

        def _worker(self):
            while self._running.is_set():
                try:
                    chunk = self._q.get(timeout=0.2)
                except queue.Empty:
                    continue
                processed = self._fx(np.frombuffer(chunk, np.int16), self.sr)
                if _socketio:
                    _socketio.emit("voice_frame",
                                   processed.tobytes(),
                                   namespace="/voice")

        # ----------------- public ctrl -----------------
        def start(self):
            if self._running.is_set(): return
            self._running.set()
            self._stream = sd.InputStream(channels=1, samplerate=self.sr,
                                          blocksize=self.block, dtype="int16",
                                          callback=self._callback)
            self._stream.start()
            threading.Thread(target=self._worker, daemon=True).start()

        def stop(self):
            if not self._running.is_set(): return
            self._running.clear()
            self._stream.stop(); self._stream.close()
            self._stream = None
            self._q = queue.Queue()

        # recording
        def rec_start(self):
            self._buf.clear(); self._rec = True; self._t0 = time.time()

        def rec_stop(self):
            self._rec = False
            dur = time.time() - self._t0
            if not 0.001 <= dur <= 3:
                return None, "Duration must be 0.001-3 s"
            pcm = b"".join(self._buf)
            return self._to_wav(pcm), None

        def _to_wav(self, pcm):
            bio = io.BytesIO()
            with wave.open(bio, "wb") as wf:
                wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(self.sr)
                wf.writeframes(pcm)
            return bio.getvalue()

    _streamer = VoiceStreamer()
else:
    _streamer = None   # mic not available – endpoints will 501


# ======================  REST endpoints  ================================
def _err(): return jsonify(error="Audio not enabled on this server"), 501

@voice_bp.route("/start_stream", methods=["POST"])
def start_stream():
    if not _streamer: return _err()
    _streamer.start(); return jsonify(status="streaming")

@voice_bp.route("/stop_stream", methods=["POST"])
def stop_stream():
    if not _streamer: return _err()
    _streamer.stop();  return jsonify(status="stopped")

@voice_bp.route("/start_record", methods=["POST"])
def start_record():
    if not _streamer: return _err()
    _streamer.rec_start(); return jsonify(status="recording")

@voice_bp.route("/stop_record", methods=["POST"])
def stop_record():
    if not _streamer: return _err()
    wav, err = _streamer.rec_stop()
    if err: return jsonify(error=err), 400
    import base64
    b64 = base64.b64encode(wav).decode()
    return jsonify(wav=b64)

# ======================  helper for app.py  =============================
def register_socketio(sio):
    global _socketio
    _socketio = sio
