from flask import Blueprint

nft_bp = Blueprint("nft", __name__, url_prefix="/nft")

from nft import routes  # Ensure routes are registered
