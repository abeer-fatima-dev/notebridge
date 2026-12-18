#!/usr/bin/env python
"""
Entry point for running the NoteBridge application.
"""
import os
from app import create_app, db

app = create_app()


if __name__ == '__main__':
    # Run the development server
    app.run(debug=True, host='0.0.0.0', port=5000)