"""
Subjects routes: create, rename, delete subjects.
"""
from flask import render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app.subjects import bp
from app import db
from app.models import Subject


@bp.route('/')
@login_required
def list_subjects():
    """List all subjects for the current user."""
    subjects = Subject.query.filter_by(user_id=current_user.id).order_by(Subject.created_at.desc()).all()
    return render_template('subjects/list.html', subjects=subjects)


@bp.route('/create', methods=['GET', 'POST'])
@login_required
def create():
    """Create a new subject."""
    if request.method == 'POST':
        name = request.form.get('name', '').strip()

        if not name:
            flash('Subject name is required.', 'danger')
        elif len(name) > 100:
            flash('Subject name must be 100 characters or less.', 'danger')
        elif Subject.query.filter_by(user_id=current_user.id, name=name).first():
            flash('A subject with this name already exists.', 'danger')
        else:
            subject = Subject(user_id=current_user.id, name=name)
            db.session.add(subject)
            db.session.commit()
            flash('Subject created successfully.', 'success')
            return redirect(url_for('subjects.list_subjects'))

    return render_template('subjects/create.html')


@bp.route('/<int:subject_id>/rename', methods=['GET', 'POST'])
@login_required
def rename(subject_id):
    """Rename an existing subject."""
    subject = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first_or_404()

    if request.method == 'POST':
        name = request.form.get('name', '').strip()

        if not name:
            flash('Subject name is required.', 'danger')
        elif len(name) > 100:
            flash('Subject name must be 100 characters or less.', 'danger')
        elif Subject.query.filter(Subject.user_id == current_user.id, Subject.name == name, Subject.id != subject_id).first():
            flash('A subject with this name already exists.', 'danger')
        else:
            subject.name = name
            db.session.commit()
            flash('Subject renamed successfully.', 'success')
            return redirect(url_for('subjects.list_subjects'))

    return render_template('subjects/rename.html', subject=subject)


@bp.route('/<int:subject_id>/delete', methods=['POST'])
@login_required
def delete(subject_id):
    """Delete a subject and all its documents."""
    subject = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first_or_404()

    # Note: Documents are deleted via cascade
    db.session.delete(subject)
    db.session.commit()
    flash('Subject and its documents deleted.', 'success')
    return redirect(url_for('subjects.list_subjects'))