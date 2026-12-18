"""
Search routes: keyword search across documents.
"""
from flask import render_template, request, jsonify, url_for
from flask_login import login_required, current_user
from app.search import bp
from app.models import Subject
from app.services.search_service import search_documents, suggest_documents


@bp.route('/')
@login_required
def search():
    """Search page with query and subject filter."""
    query = request.args.get('q', '').strip()
    subject_id = request.args.get('subject_id', type=int)

    results = []
    if query:
        results = search_documents(current_user.id, query, subject_id)

    subjects = Subject.query.filter_by(user_id=current_user.id).all()

    return render_template('search/search.html', query=query, subject_id=subject_id, subjects=subjects, results=results)


@bp.route('/suggestions')
@login_required
def suggestions():
    """Return short, partial-match suggestions for the navbar search."""
    query = request.args.get('q', '').strip()
    if len(query) < 2:
        return jsonify(suggestions=[])

    results = suggest_documents(current_user.id, query[:100], limit=6)
    return jsonify(suggestions=[
        {
            'filename': result.document.filename,
            'subject': result.subject_name,
            'snippet': result.snippet,
            'url': url_for('documents.view', doc_id=result.document.id),
        }
        for result in results
    ])