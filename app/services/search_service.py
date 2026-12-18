"""
Full-text search service using PostgreSQL tsvector.

Provides search across user's documents with snippets and subject filtering.
"""
from flask import current_app
from app import db
from app.models import Document, Subject
from sqlalchemy import func, text, or_


class SearchResult:
    """Represents a single search result with snippet and rank."""
    def __init__(self, document, snippet, rank, subject_name):
        self.document = document
        self.snippet = snippet
        self.rank = rank  # 0.0 to 1.0
        self.subject_name = subject_name


def search_documents(user_id, query, subject_id=None, limit=20):
    """
    Search user's documents using PostgreSQL full-text search.

    Args:
        user_id: Current user ID
        query: Search query string
        subject_id: Optional subject ID to filter by
        limit: Maximum results to return

    Returns:
        List of SearchResult objects
    """
    if not query or not query.strip():
        return []

    if db.session.bind and db.session.bind.dialect.name != 'postgresql':
        return _fallback_search(user_id, query, subject_id, limit)
    # Sanitize query for tsquery
    sanitized_query = _sanitize_tsquery(query)
    if not sanitized_query:
        return []

    try:
        # Build the search query using raw SQL for tsvector/tsquery
        # This is more reliable than trying to use SQLAlchemy's func.to_tsvector
        sql = """
            SELECT
                d.id,
                d.filename,
                d.file_type,
                d.subject_id,
                d.extracted_text,
                d.uploaded_at,
                s.name as subject_name,
                CASE
                    WHEN to_tsvector('english', coalesce(d.extracted_text, ''))
                         @@ plainto_tsquery('english', :query)
                    THEN ts_rank_cd(
                        to_tsvector('english', coalesce(d.extracted_text, '')),
                        plainto_tsquery('english', :query)
                    )
                    ELSE 0.1
                END as rank,
                CASE
                    WHEN to_tsvector('english', coalesce(d.extracted_text, ''))
                         @@ plainto_tsquery('english', :query)
                    THEN ts_headline('english', d.extracted_text, plainto_tsquery('english', :query),
                        'StartSel=<mark>, StopSel=</mark>, MaxWords=35, MinWords=15, ShortWord=3, HighlightAll=TRUE')
                    ELSE left(coalesce(d.extracted_text, 'Matched by document title or subject.'), 200)
                END as snippet
            FROM documents d
            JOIN subjects s ON d.subject_id = s.id
            WHERE d.user_id = :user_id
            AND (
                to_tsvector('english', coalesce(d.extracted_text, ''))
                    @@ plainto_tsquery('english', :query)
                OR d.filename ILIKE :pattern
                OR s.name ILIKE :pattern
            )
        """

        params = {
            'user_id': user_id,
            'query': sanitized_query,
            'pattern': f'%{sanitized_query}%',
        }

        if subject_id:
            sql += " AND d.subject_id = :subject_id"
            params['subject_id'] = subject_id

        sql += " ORDER BY rank DESC LIMIT :limit"
        params['limit'] = limit

        result = db.session.execute(text(sql), params)

        search_results = []
        for row in result:
            # If ts_headline returns None (e.g., no extracted_text), create fallback snippet
            snippet = row.snippet
            if not snippet and row.extracted_text:
                snippet = _create_fallback_snippet(row.extracted_text, sanitized_query)
            elif not snippet:
                snippet = "No preview available"

            # Create a minimal document object for the template
            doc_obj = type('Doc', (), {
                'id': row.id,
                'filename': row.filename,
                'file_type': row.file_type,
                'subject_id': row.subject_id,
                'uploaded_at': row.uploaded_at,
                'subject': type('Subject', (), {'name': row.subject_name})()
            })()

            search_results.append(SearchResult(
                document=doc_obj,
                snippet=snippet,
                rank=float(row.rank) if row.rank else 0.0,
                subject_name=row.subject_name
            ))

        return search_results

    except Exception as e:
        current_app.logger.error(f'Search error: {e}', exc_info=True)
        db.session.rollback()
        # Fallback to simple ILIKE search if tsvector fails
        return _fallback_search(user_id, query, subject_id, limit)


def suggest_documents(user_id, query, limit=6):
    """Find partial matches for live search suggestions."""
    if not query or len(query.strip()) < 2:
        return []
    return _fallback_search(user_id, query[:100], limit=limit)


def _sanitize_tsquery(query):
    """
    Sanitize query for PostgreSQL plainto_tsquery.
    plainto_tsquery treats input as plain text, so we just need to clean it.
    """
    # Remove special characters that could cause issues
    import re
    # Keep alphanumeric, spaces, hyphens, apostrophes
    cleaned = re.sub(r'[^\w\s\-\']', ' ', query)
    # Collapse whitespace
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    return cleaned if cleaned else None


def _create_fallback_snippet(text, query, max_length=200):
    """Create a simple snippet when ts_headline is not available."""
    if not text:
        return "No preview available"

    import re
    query_words = query.lower().split()
    text_lower = text.lower()

    # Find first occurrence of any query word
    best_pos = len(text)
    for word in query_words:
        pos = text_lower.find(word)
        if pos != -1 and pos < best_pos:
            best_pos = pos

    if best_pos == len(text):
        # No match found, return beginning
        return text[:max_length] + ('...' if len(text) > max_length else '')

    # Center snippet around match
    start = max(0, best_pos - max_length // 2)
    end = min(len(text), start + max_length)

    snippet = text[start:end]
    if start > 0:
        snippet = '...' + snippet
    if end < len(text):
        snippet = snippet + '...'

    return snippet


def _fallback_search(user_id, query, subject_id=None, limit=20):
    """Fallback search using ILIKE when tsvector is not available."""
    try:
        search_term = f'%{_sanitize_tsquery(query)}%'

        q = db.session.query(Document).join(Subject).filter(
            Document.user_id == user_id
        ).filter(
            or_(
                Document.extracted_text.ilike(search_term),
                Document.filename.ilike(search_term),
                Subject.name.ilike(search_term)
            )
        )

        if subject_id:
            q = q.filter(Document.subject_id == subject_id)

        documents = q.order_by(Document.uploaded_at.desc()).limit(limit).all()

        results = []
        for doc in documents:
            snippet = _create_fallback_snippet(doc.extracted_text or '', query)
            results.append(SearchResult(
                document=doc,
                snippet=snippet,
                rank=0.5,  # Default rank
                subject_name=doc.subject.name
            ))

        return results
    except Exception as e:
        current_app.logger.error(f'Fallback search error: {e}')
        db.session.rollback()
        return []


def update_search_vector(document_id):
    """
    Update the search_vector for a single document.
    Call this after text extraction.
    """
    try:
        document = Document.query.get(document_id)
        if not document or not document.extracted_text:
            return False

        if db.session.bind and db.session.bind.dialect.name != 'postgresql':
            document.search_vector = document.extracted_text.lower()
            db.session.commit()
            return True

        # Update search_vector using to_tsvector
        sql = text("""
            UPDATE documents
            SET search_vector = to_tsvector('english', :text)
            WHERE id = :doc_id
        """)
        db.session.execute(sql, {'text': document.extracted_text, 'doc_id': document_id})
        db.session.commit()
        return True
    except Exception as e:
        current_app.logger.error(f'Failed to update search vector for document {document_id}: {e}')
        db.session.rollback()
        return False


def update_all_search_vectors(user_id=None):
    """Update search vectors for all documents (or user's documents)."""
    try:
        q = Document.query.filter(Document.extracted_text.isnot(None))
        if user_id:
            q = q.filter(Document.user_id == user_id)

        documents = q.all()
        count = 0
        for doc in documents:
            if update_search_vector(doc.id):
                count += 1
        return count
    except Exception as e:
        current_app.logger.error(f'Failed to update search vectors: {e}')
        return 0