"""
Documents routes: upload, list, view, download, delete.
"""
import io
import os
from flask import render_template, redirect, url_for, flash, request, send_file, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app.documents import bp
from app import db
from app.models import Subject, Document
from app.services.storage import save_file, get_file_path, delete_file, file_exists, download_file
from app.services.extractor import extract_text
from app.services.search_service import update_search_vector
from app.services.summarizer import summarize_text


def allowed_file(filename):
    """Check if file extension is allowed."""
    allowed = current_app.config['ALLOWED_EXTENSIONS']
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in allowed


def get_file_type(filename):
    """Extract file type from filename."""
    return filename.rsplit('.', 1)[1].lower() if '.' in filename else ''


@bp.route('/upload', methods=['GET', 'POST'])
@login_required
def upload():
    """Upload a new document."""
    subjects = Subject.query.filter_by(user_id=current_user.id).all()

    if not subjects:
        flash('Please create a subject first.', 'warning')
        return redirect(url_for('subjects.create'))

    # Pre-select subject if provided in query string
    preselected_subject_id = request.args.get('subject_id', type=int)

    if request.method == 'POST':
        subject_id = request.form.get('subject_id', type=int)
        file = request.files.get('file')

        if not subject_id:
            flash('Please select a subject.', 'danger')
        elif not file or file.filename == '':
            flash('No file selected.', 'danger')
        else:
            subject = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first()
            if not subject:
                flash('Invalid subject.', 'danger')
            elif not allowed_file(file.filename):
                flash('File type not allowed. Allowed: PDF, DOCX, TXT.', 'danger')
            else:
                # Check file size (Flask's MAX_CONTENT_LENGTH handles this globally,
                # but we can also check here for better UX)
                file.seek(0, os.SEEK_END)
                file_size = file.tell()
                file.seek(0)

                max_size = current_app.config['MAX_CONTENT_LENGTH']
                if file_size > max_size:
                    flash(f'File size exceeds the {max_size // (1024*1024)} MB limit.', 'danger')
                else:
                    try:
                        # Save file to storage
                        blob_path, saved_filename = save_file(file, current_user.id, subject_id, file.filename)
                        file_type = get_file_type(file.filename)

                        # Create document record
                        document = Document(
                            user_id=current_user.id,
                            subject_id=subject_id,
                            filename=saved_filename,
                            file_type=file_type,
                            blob_path=blob_path
                        )
                        db.session.add(document)
                        db.session.commit()

                        # Extract text in background (for now, do it synchronously)
                        # In production, this should be a background task
                        try:
                            result = extract_text(blob_path, file_type)
                            if result.success and result.has_text:
                                document.extracted_text = result.text
                                db.session.commit()
                                # Update search vector for full-text search
                                update_search_vector(document.id)
                                flash('Document uploaded successfully!', 'success')
                                if result.warning:
                                    flash(result.warning, 'warning')
                            elif result.success and not result.has_text:
                                # Extraction succeeded but no text found
                                db.session.commit()
                                flash('Document uploaded, but no text could be extracted.', 'warning')
                                if result.warning:
                                    flash(result.warning, 'warning')
                            else:
                                # Extraction failed
                                db.session.commit()
                                flash(f'Document uploaded, but text extraction failed: {result.error}', 'warning')
                        except Exception as e:
                            current_app.logger.warning(f'Text extraction failed for document {document.id}: {e}')
                            flash('Document uploaded, but text extraction encountered an error.', 'warning')

                        return redirect(url_for('documents.list_documents', subject_id=subject_id))
                    except Exception as e:
                        current_app.logger.error(f'Upload failed: {e}')
                        flash('Upload failed. Please try again.', 'danger')

    return render_template('documents/upload.html', subjects=subjects, preselected_subject_id=preselected_subject_id)


@bp.route('/subject/<int:subject_id>')
@login_required
def list_documents(subject_id):
    """List documents for a subject."""
    subject = Subject.query.filter_by(id=subject_id, user_id=current_user.id).first_or_404()
    documents = Document.query.filter_by(subject_id=subject_id).order_by(Document.uploaded_at.desc()).all()
    return render_template('documents/list.html', subject=subject, documents=documents)


@bp.route('/<int:doc_id>/view')
@login_required
def view(doc_id):
    """View document details."""
    document = Document.query.filter_by(id=doc_id, user_id=current_user.id).first_or_404()
    return render_template('documents/view.html', document=document)


@bp.route('/<int:doc_id>/summarize', methods=['POST'])
@login_required
def summarize(doc_id):
    """Generate summary for a document."""
    document = Document.query.filter_by(id=doc_id, user_id=current_user.id).first_or_404()

    if not document.extracted_text:
        flash('No extracted text available for this document.', 'warning')
        return redirect(url_for('documents.view', doc_id=doc_id))

    # Get sentences count from form (default 3)
    sentences_count = request.form.get('sentences_count', 3, type=int)
    sentences_count = max(1, min(sentences_count, 10))

    # Get algorithm from form (default lsa)
    algorithm = request.form.get('algorithm', 'lsa')
    if algorithm not in ['lsa', 'text_rank', 'lex_rank']:
        algorithm = 'lsa'

    try:
        result = summarize_text(document.extracted_text, sentences_count, algorithm=algorithm)
        if result.success and result.has_summary:
            document.summary = result.summary
            db.session.commit()
            if result.warning:
                flash(f'Summary generated with a fallback: {result.warning}', 'warning')
            else:
                flash('Summary generated successfully!', 'success')
        elif result.success and not result.has_summary:
            flash('Could not generate summary from this text.', 'warning')
        else:
            flash(f'Summary generation failed: {result.error}', 'danger')
    except Exception as e:
        current_app.logger.error(f'Summary generation failed for document {doc_id}: {e}')
        flash('Summary generation encountered an error.', 'danger')

    return redirect(url_for('documents.view', doc_id=doc_id))


@bp.route('/<int:doc_id>/download')
@login_required
def download(doc_id):
    """Download a document."""
    document = Document.query.filter_by(id=doc_id, user_id=current_user.id).first_or_404()

    if not file_exists(document.blob_path):
        flash('File not found in storage.', 'danger')
        return redirect(url_for('documents.view', doc_id=doc_id))

    try:
        # Download file from storage (works for both local and Azure)
        file_bytes = download_file(document.blob_path)
        return send_file(
            io.BytesIO(file_bytes),
            as_attachment=True,
            download_name=document.filename,
            mimetype=_get_content_type(document.filename)
        )
    except Exception as e:
        current_app.logger.error(f'Download failed for document {doc_id}: {e}')
        flash('Download failed. Please try again.', 'danger')
        return redirect(url_for('documents.view', doc_id=doc_id))


def _get_content_type(filename):
    """Determine content type from filename."""
    ext = filename.lower().split('.')[-1] if '.' in filename else ''
    content_types = {
        'pdf': 'application/pdf',
        'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'txt': 'text/plain',
    }
    return content_types.get(ext, 'application/octet-stream')


@bp.route('/<int:doc_id>/delete', methods=['POST'])
@login_required
def delete(doc_id):
    """Delete a document."""
    document = Document.query.filter_by(id=doc_id).first()
    if not document:
        flash('Document not found.', 'danger')
        return redirect(url_for('main.dashboard'))
    if document.user_id != current_user.id:
        flash('You do not have permission to delete this document.', 'danger')
        return redirect(url_for('main.dashboard'))
    subject_id = document.subject_id

    # Delete from storage
    try:
        delete_file(document.blob_path)
    except Exception as e:
        current_app.logger.warning(f'Failed to delete file from storage: {e}')

    # Delete from database
    db.session.delete(document)
    db.session.commit()

    flash('Document deleted successfully.', 'success')
    return redirect(url_for('documents.list_documents', subject_id=subject_id))