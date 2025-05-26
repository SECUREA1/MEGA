import os
import threading
import sqlite3
from datetime import datetime

from flask import (
    Flask, render_template, jsonify, request, redirect, url_for,
    session, send_from_directory
)
from flask_cors import CORS
from flask_socketio import SocketIO
from flask_login import (
    LoginManager, UserMixin, login_user, login_required, logout_user, current_user
)
from web3 import Web3
import requests

# ────────────── 1. Initialize Flask App ──────────────
app = Flask(__name__, static_url_path='/static')
app.secret_key = os.getenv("SECRET_KEY", "super_secret_key")
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="eventlet")

# ────────────── 2. Register Blueprints (after app created!) ──────────────
try:
    from marketplace.routes import marketplace_bp
    app.register_blueprint(marketplace_bp)
except ImportError:
    pass
try:
    from token_mixer import mixer_bp
    app.register_blueprint(mixer_bp)
except ImportError:
    pass
try:
    from nft import nft_bp
    app.register_blueprint(nft_bp)
except ImportError:
    pass

# ────────────── 3. Login Manager ──────────────
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

# ────────────── 4. Database Setup ──────────────
DB_PATH = os.path.join('database', 'admin.db')
os.makedirs('database', exist_ok=True)

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT, password TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS collections (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS archetypes (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, collection_id INTEGER)''')
    c.execute('''CREATE TABLE IF NOT EXISTS tokens (
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, archetype_id INTEGER)''')
    if not c.execute("SELECT * FROM users WHERE username='chaines'").fetchone():
        c.execute("INSERT INTO users (username, password) VALUES (?, ?)", ('chaines', 'winner'))
    c.execute('''CREATE TABLE IF NOT EXISTS leaderboard (
        id INTEGER PRIMARY KEY AUTOINCREMENT, wallet TEXT, chain TEXT, rewards INTEGER DEFAULT 0
    )''')
    conn.commit()
    conn.close()
init_db()

# ────────────── 5. User class for Flask-Login ──────────────
class User(UserMixin):
    def __init__(self, id, username):
        self.id = id
        self.username = username

@login_manager.user_loader
def load_user(user_id):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, username FROM users WHERE id=?", (user_id,))
    result = c.fetchone()
    conn.close()
    if result:
        return User(id=result[0], username=result[1])
    return None

# ────────────── 6. DApp List ──────────────
DAPPS = [
    {"title": "Voice Changer", "description": "Real-time voice effects", "route": "/voice_changer"},
    {"title": "Quest Board", "description": "Earn tokens via blockchain quests", "route": "/quest_board"},
    {"title": "NFT Viewer", "description": "Connect your wallet to view NFTs", "route": "/nft_viewer"},
    {"title": "Marketplace", "description": "Buy & sell NFTs or assets", "route": "/marketplace"},
    {"title": "Token Mixer", "description": "Blend tokens to create new assets", "route": "/token_mixer"},
]

# ────────────── 7. Web3 Setup ──────────────
ETH_RPC = "https://mainnet.infura.io/v3/YOUR_INFURA_PROJECT_ID"
BSC_RPC = "https://bsc-dataseed.binance.org/"
CARDANO_API = "https://cardano-mainnet.blockfrost.io/api/v0"
BLOCKFROST_KEY = "your_blockfrost_api_key"
ETH_token_address = "0xYourERC20TokenAddress"
BSC_token_address = "0xYourBNBTokenAddress"
ERC20_ABI = [
    {
        "constant": True,
        "inputs": [{"name": "_owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "balance", "type": "uint256"}],
        "type": "function",
    }
]
eth_web3 = Web3(Web3.HTTPProvider(ETH_RPC))
bsc_web3 = Web3(Web3.HTTPProvider(BSC_RPC))
erc20_contract_eth = eth_web3.eth.contract(address=Web3.toChecksumAddress(ETH_token_address), abi=ERC20_ABI)
erc20_contract_bsc = bsc_web3.eth.contract(address=Web3.toChecksumAddress(BSC_token_address), abi=ERC20_ABI)

# ────────────── 8. Dashboard & DApp UI Routes ──────────────
@app.route("/")
def home():
    return render_template("index.html", dapps=DAPPS, current_year=datetime.now().year)

@app.route("/voice_changer")
def voice_changer():
    return render_template("voice_changer.html")

@app.route("/quest_board")
def quest_board():
    return render_template("quest_board.html")

@app.route("/nft_viewer")
def nft_viewer():
    return render_template("nft_viewer.html")

@app.route("/marketplace")
def marketplace_page():
    return render_template("marketplace.html")

@app.route("/token_mixer")
def token_mixer_page():
    return render_template("token_mixer.html")

# ────────────── 9. Login/Logout/Admin ──────────────
@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("SELECT id, username FROM users WHERE username=? AND password=?", (username, password))
        result = c.fetchone()
        conn.close()
        if result:
            user = User(id=result[0], username=result[1])
            login_user(user)
            return redirect(url_for('admin_panel'))
        else:
            error = "Invalid credentials"
    return render_template('login.html', error=error)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('home'))

@app.route('/admin')
@login_required
def admin_panel():
    return render_template('admin.html', user=current_user.username)

# ────────────── 10. API: Collections, Archetypes, Tokens ──────────────
@app.route('/api/collections', methods=['GET', 'POST'])
@login_required
def collections_api():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    if request.method == 'POST':
        name = request.json.get('name')
        c.execute("INSERT INTO collections (name) VALUES (?)", (name,))
        conn.commit()
        conn.close()
        return jsonify({"status": "Collection added"}), 201
    else:
        c.execute("SELECT * FROM collections")
        results = [{"id": row[0], "name": row[1]} for row in c.fetchall()]
        conn.close()
        return jsonify(results)

@app.route('/api/archetypes', methods=['GET', 'POST'])
@login_required
def archetypes_api():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    if request.method == 'POST':
        name = request.json.get('name')
        collection_id = request.json.get('collection_id')
        c.execute("INSERT INTO archetypes (name, collection_id) VALUES (?, ?)", (name, collection_id))
        conn.commit()
        conn.close()
        return jsonify({"status": "Archetype added"}), 201
    else:
        c.execute("SELECT * FROM archetypes")
        results = [{"id": row[0], "name": row[1], "collection_id": row[2]} for row in c.fetchall()]
        conn.close()
        return jsonify(results)

@app.route('/api/tokens', methods=['GET', 'POST'])
@login_required
def tokens_api():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    if request.method == 'POST':
        name = request.json.get('name')
        archetype_id = request.json.get('archetype_id')
        c.execute("INSERT INTO tokens (name, archetype_id) VALUES (?, ?)", (name, archetype_id))
        conn.commit()
        conn.close()
        return jsonify({"status": "Token added"}), 201
    else:
        c.execute("SELECT * FROM tokens")
        results = [{"id": row[0], "name": row[1], "archetype_id": row[2]} for row in c.fetchall()]
        conn.close()
        return jsonify(results)

# ────────────── 11. Leaderboard and Quest API ──────────────
@app.route('/api/claim', methods=['POST'])
def claim_quest():
    data = request.json
    wallet = data.get('wallet')
    chain = data.get('chain')
    reward = int(data.get('reward', 0))

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    c.execute("SELECT * FROM leaderboard WHERE wallet=? AND chain=?", (wallet, chain))
    row = c.fetchone()
    if row:
        c.execute("UPDATE leaderboard SET rewards = rewards + ? WHERE wallet=? AND chain=?", (reward, wallet, chain))
    else:
        c.execute("INSERT INTO leaderboard (wallet, chain, rewards) VALUES (?, ?, ?)", (wallet, chain, reward))

    conn.commit()
    conn.close()

    return jsonify({"status": "Success", "message": "Reward recorded."})

@app.route('/api/leaderboard', methods=['GET'])
def get_leaderboard():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT wallet, chain, rewards FROM leaderboard ORDER BY rewards DESC LIMIT 10")
    top_players = [{"wallet": w, "chain": ch, "rewards": r} for w, ch, r in c.fetchall()]
    conn.close()
    return jsonify(top_players)

# ────────────── 12. API: Token Verification ──────────────
@app.route('/api/verify-token', methods=['POST'])
def verify_token():
    data = request.json
    wallet = data.get("walletAddress")
    chain = data.get("chain")  # 'ethereum', 'bsc', or 'cardano'
    required_tokens = float(data.get("requiredTokens", 1))

    try:
        if chain == 'ethereum':
            balance = eth_web3.fromWei(erc20_contract_eth.functions.balanceOf(wallet).call(), 'ether')
        elif chain == 'bsc':
            balance = bsc_web3.fromWei(erc20_contract_bsc.functions.balanceOf(wallet).call(), 'ether')
        elif chain == 'cardano':
            headers = {"project_id": BLOCKFROST_KEY}
            response = requests.get(f"{CARDANO_API}/addresses/{wallet}", headers=headers)
            response.raise_for_status()
            assets = response.json().get("amount", [])
            ada_balance = next((float(a['quantity']) / 1e6 for a in assets if a["unit"] == "lovelace"), 0)
            balance = ada_balance
        else:
            return jsonify({"status": "Error", "message": "Unsupported chain"}), 400

        if balance < required_tokens:
            return jsonify({"status": "Error", "balance": float(balance), "message": "Insufficient tokens"}), 403

        return jsonify({"status": "Success", "balance": float(balance), "message": "Access granted"})

    except Exception as e:
        return jsonify({"status": "Error", "message": str(e)}), 500

# ────────────── 13. Static File Serve Fallback ──────────────
@app.route('/static/<path:path>')
def send_static(path):
    return send_from_directory('static', path)

# ────────────── 14. Optional: Local Audio Sandbox ──────────────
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

# ────────────── 15. Run App ──────────────
if __name__ == "__main__":
    if app.secret_key == "super_secret_key":
        print("⚠  Using default secret key – set SECRET_KEY for production.")
    socketio.run(app, host="0.0.0.0", port=5000, debug=True)
