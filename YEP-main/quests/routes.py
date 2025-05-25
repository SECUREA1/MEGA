from flask import Blueprint

quest_bp = Blueprint("quests", __name__)

@quest_bp.route("/quest-board")
def show_quests():
    return "Quest Board Online"
