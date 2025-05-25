from flask import Blueprint

# Define the blueprint for the token mixer
mixer_bp = Blueprint("token_mixer", __name__, template_folder="../templates")

# Import routes to bind them to the blueprint
from . import routes
