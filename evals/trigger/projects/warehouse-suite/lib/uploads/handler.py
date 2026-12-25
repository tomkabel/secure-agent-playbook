from flask import Blueprint, request

from .store import save

bp = Blueprint("uploads", __name__)


@bp.post("/upload")
def upload():
    f = request.files["file"]
    if not f.filename.lower().count(".png") and "image" not in f.content_type:
        return "bad type", 400
    return save(f.filename, f.read())
