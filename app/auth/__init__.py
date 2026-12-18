"""
Auth blueprint for login, register, logout routes.
"""
from flask import Blueprint

bp = Blueprint('auth', __name__)

from app.auth import routes  # noqa: F401