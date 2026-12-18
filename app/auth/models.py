"""
User loader for Flask-Login.
"""
from app.models import User
from app import login_manager
from sqlalchemy.exc import OperationalError


@login_manager.user_loader
def load_user(user_id):
    """Load user by ID for Flask-Login session management."""
    try:
        return User.query.get(int(user_id))
    except (OperationalError, ValueError):
        return None