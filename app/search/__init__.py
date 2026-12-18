"""
Search blueprint for full-text search.
"""
from flask import Blueprint

bp = Blueprint('search', __name__)

from app.search import routes  # noqa: F401