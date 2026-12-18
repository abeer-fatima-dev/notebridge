"""
Main routes: dashboard and index page.
"""
from flask import render_template, redirect, url_for
from flask_login import login_required, current_user
from app.main import bp


@bp.route('/')
def index():
    """Landing page - redirect to dashboard if logged in, else to login."""
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    return render_template('index.html')


@bp.route('/dashboard')
@login_required
def dashboard():
    """User dashboard showing subjects, recent uploads, and search."""
    from app.models import Subject, Document
    subjects = Subject.query.filter_by(user_id=current_user.id).order_by(Subject.created_at.desc()).all()
    recent_documents = Document.query.filter_by(user_id=current_user.id).order_by(Document.uploaded_at.desc()).limit(5).all()
    total_documents = Document.query.filter_by(user_id=current_user.id).count()
    return render_template('dashboard.html', subjects=subjects, recent_documents=recent_documents, total_documents=total_documents)