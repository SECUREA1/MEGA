from flask import Blueprint, render_template, jsonify, request, current_app
import os
import uuid
import sqlite3

marketplace_bp = Blueprint("marketplace", __name__, url_prefix="/marketplace")
DB_PATH = os.path.join(os.getcwd(), 'database', 'admin.db')

# === Route: Marketplace Page ===
@marketplace_bp.route("/", methods=["GET"])
def index():
    return render_template("marketplace.html")


# === Route: Upload New Music Track (DB version) ===
@marketplace_bp.route("/api/upload", methods=["POST"])
def upload_track():
    title = request.form.get("title")
    wallet = request.form.get("wallet")
    file = request.files.get("file")
    chain = request.form.get("chain", "ethereum")  # default chain

    if not all([title, wallet, file]):
        return jsonify({"status": "error", "message": "Missing required fields"}), 400

    # Validate file type
    if not file.filename.endswith(('.mp3', '.wav')):
        return jsonify({"status": "error", "message": "Only .mp3 or .wav files allowed"}), 400

    # Save file
    upload_dir = os.path.join(current_app.root_path, 'static', 'uploads')
    os.makedirs(upload_dir, exist_ok=True)
    filename = f"{uuid.uuid4().hex}_{file.filename}"
    path = os.path.join(upload_dir, filename)
    file.save(path)

    # Save metadata to DB
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        INSERT INTO marketplace_items (title, wallet, filename, chain, type, price)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (title, wallet, filename, chain, 'audio', '0.99'))
    conn.commit()
    conn.close()

    return jsonify({
        "status": "success",
        "message": f"Uploaded '{title}' by {wallet}",
        "media_url": f"/static/uploads/{filename}"
    })


# === Route: Get Marketplace Items (DB version) ===
@marketplace_bp.route("/api/items", methods=["GET"])
def get_items():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT id, title, filename, chain, type, price FROM marketplace_items")
    rows = c.fetchall()
    conn.close()

    items = []
    for row in rows:
        items.append({
            "id": row[0],
            "title": row[1],
            "media_url": f"/static/uploads/{row[2]}",
            "chain": row[3],
            "type": row[4],
            "price": row[5]
        })
    return jsonify(items)


# === Route: Simulate Purchase ===
@marketplace_bp.route("/api/purchase", methods=["POST"])
def purchase_item():
    data = request.json
    track_id = data.get("track_id")
    wallet = data.get("wallet")
    chain = data.get("chain")

    print(f"🔐 Purchase request: Track ID {track_id}, Wallet: {wallet}, Chain: {chain}")

    return jsonify({
        "status": "success",
        "message": f"Simulated purchase of item {track_id} on {chain.upper()} for wallet {wallet}"
    })


# === Legacy or Mock Items (Disabled for now) ===
# You can re-enable for testing if DB is down
"""
ITEM_STORE = [
    {
        "id": "1",
        "title": "Lo-Fi Chill Pack",
        "price": "0.05",
        "chain": "ethereum",
        "media_url": "https://ipfs.io/ipfs/QmSampleAudio.mp3",
        "type": "audio"
    },
    {
        "id": "2",
        "title": "3D Sound Stage",
        "price": "1.2",
        "chain": "solana",
        "media_url": "https://ipfs.io/ipfs/QmSampleModel.glb",
        "type": "glb"
    },
    {
        "id": "3",
        "title": "Bass Drop",
        "price": "1.5",
        "chain": "cardano",
        "media_url": "/static/music/bass_drop.mp3",
        "type": "audio"
    }
]
"""
