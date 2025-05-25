from flask import Blueprint

# ──────────────────────────────────────────────
# NFT Viewer Blueprint Setup
# ──────────────────────────────────────────────
nft_bp = Blueprint("nft", __name__, url_prefix="/nft")

# Import routes to register them with the blueprint
from nft import routes  # noqa: E402, F401
from flask import render_template
from nft import nft_bp

@nft_bp.route("/")
def nft_viewer_home():
    return render_template("nft-viewer.html")
