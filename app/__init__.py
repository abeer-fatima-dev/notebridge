"""
NoteBridge application factory.

This module creates and configures the Flask application.
"""
import os
from flask import Flask
from flask_login import LoginManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

from app.config import config

# Initialize extensions (without app binding)
db = SQLAlchemy()
login_manager = LoginManager()
migrate = Migrate()

# Configure login manager
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Please log in to access this page.'
login_manager.login_message_category = 'info'


def create_app(config_name=None):
    """
    Application factory function.

    Args:
        config_name: Configuration name ('development', 'production', 'testing').
                     Defaults to FLASK_ENV env var or 'development'.

    Returns:
        Configured Flask application instance.
    """
    if config_name is None:
        config_name = os.getenv('FLASK_ENV', 'development')

    app = Flask(__name__)
    app.config.from_object(config[config_name])

    # Ensure upload folder exists for local storage
    if app.config['STORAGE_MODE'] == 'local':
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # Initialize extensions with app
    db.init_app(app)
    login_manager.init_app(app)
    migrate.init_app(app, db)

    # Import models to register them with SQLAlchemy
    from app import models  # noqa: F401
    # Import auth models to register user_loader
    from app.auth import models as auth_models  # noqa: F401

    # Import and register blueprints
    from app.auth import bp as auth_bp
    app.register_blueprint(auth_bp, url_prefix='/auth')

    from app.subjects import bp as subjects_bp
    app.register_blueprint(subjects_bp, url_prefix='/subjects')

    from app.documents import bp as documents_bp
    app.register_blueprint(documents_bp, url_prefix='/documents')

    from app.search import bp as search_bp
    app.register_blueprint(search_bp, url_prefix='/search')

    # Main routes (dashboard, index)
    from app.main import bp as main_bp
    app.register_blueprint(main_bp)

    # Error handlers
    register_error_handlers(app)

    # Shell context for flask shell
    @app.shell_context_processor
    def make_shell_context():
        return {'db': db, 'User': models.User, 'Subject': models.Subject, 'Document': models.Document}

    return app


def register_error_handlers(app):
    """Register error handlers for common HTTP errors."""

    @app.errorhandler(404)
    def not_found_error(error):
        from flask import render_template
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def internal_error(error):
        from flask import render_template
        # Log the actual error for debugging
        app.logger.error(f'Internal Server Error: {error}', exc_info=True)
        db.session.rollback()
        return render_template('errors/500.html'), 500

    @app.errorhandler(413)
    def request_entity_too_large(error):
        from flask import flash, redirect, url_for
        flash('File size exceeds the 20 MB limit.', 'danger')
        return redirect(url_for('documents.upload')), 413