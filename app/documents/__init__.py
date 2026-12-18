"""
Documents blueprint for upload, list, download, delete.
"""
from flask import Blueprint

bp = Blueprint('documents', __name__)

from app.documents import routes  # noqa: F401