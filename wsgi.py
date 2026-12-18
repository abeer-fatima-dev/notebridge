"""
WSGI entry point for production deployment (gunicorn).
This file is used by gunicorn to serve the application.
"""
import os
from app import create_app

# Get config from environment, default to production
config_name = os.getenv('FLASK_ENV', 'production')
app = create_app(config_name)

if __name__ == '__main__':
    app.run()