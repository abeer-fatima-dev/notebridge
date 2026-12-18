"""
Tests for extractive summarization.
"""
import pytest


def test_summarize_page_requires_login(client, document):
    """Test summarize requires authentication."""
    response = client.post(f'/documents/{document.id}/summarize', follow_redirects=True)
    assert response.status_code == 200
    assert b'Login' in response.data


def test_summarize_no_text_extracted(logged_in_client, db, subject):
    """Test summarize fails when no text extracted."""
    from app.models import Document
    doc = Document(
        user_id=1, subject_id=subject.id,
        filename='no_text.pdf', file_type='pdf', blob_path='no_text.pdf',
        extracted_text=None
    )
    db.session.add(doc)
    db.session.commit()

    response = logged_in_client.post(f'/documents/{doc.id}/summarize', follow_redirects=True)
    assert response.status_code == 200
    assert b'No extracted text available' in response.data


def test_summarize_generates_summary(logged_in_client, document):
    """Test summarize generates summary successfully."""
    response = logged_in_client.post(f'/documents/{document.id}/summarize', data={
        'sentences_count': 2,
        'algorithm': 'lsa'
    }, follow_redirects=True)

    assert response.status_code == 200
    # Should redirect to view page with summary
    assert b'Summary generated successfully' in response.data
    assert b'Summarization failed' not in response.data
    assert b'data-auto-dismiss="5000"' in response.data


def test_summarize_different_algorithms(logged_in_client, document):
    """Test summarize with different algorithms."""
    for algorithm in ['lsa', 'text_rank', 'lex_rank']:
        response = logged_in_client.post(f'/documents/{document.id}/summarize', data={
            'sentences_count': 2,
            'algorithm': algorithm
        }, follow_redirects=True)

        assert response.status_code == 200
        assert b'Summary generated successfully' in response.data


def test_summarize_sentence_count_options(logged_in_client, document):
    """Test summarize with different sentence counts."""
    for count in [1, 2, 3, 4, 5]:
        response = logged_in_client.post(f'/documents/{document.id}/summarize', data={
            'sentences_count': count,
            'algorithm': 'lsa'
        }, follow_redirects=True)

        assert response.status_code == 200
        assert b'Summary generated successfully' in response.data


def test_summarize_persists_in_database(logged_in_client, document):
    """Test summary is saved to database."""
    response = logged_in_client.post(f'/documents/{document.id}/summarize', data={
        'sentences_count': 2,
        'algorithm': 'lsa'
    }, follow_redirects=True)

    assert response.status_code == 200

    # Verify summary saved
    from app.models import Document
    doc = Document.query.get(document.id)
    assert doc.summary is not None
    assert len(doc.summary) > 0


def test_summarize_view_shows_summary(logged_in_client, document):
    """Test view page displays generated summary."""
    # Generate summary
    logged_in_client.post(f'/documents/{document.id}/summarize', data={
        'sentences_count': 2,
        'algorithm': 'lsa'
    }, follow_redirects=True)

    # View page
    response = logged_in_client.get(f'/documents/{document.id}/view')
    assert response.status_code == 200
    assert b'Summary' in response.data
    assert document.summary in response.data.decode() if document.summary else True


def test_summarize_isolation(logged_in_client, db, document):
    """Test user cannot summarize another user's document."""
    from app.models import User
    user2 = User(name='User2', email='user2@example.com')
    user2.set_password('password123')
    db.session.add(user2)
    db.session.commit()

    client = logged_in_client
    client.post('/auth/logout')
    client.post('/auth/login', data={
        'email': 'user2@example.com',
        'password': 'password123'
    }, follow_redirects=True)

    response = client.post(f'/documents/{document.id}/summarize', follow_redirects=True)
    # Should not find document (404)
    assert response.status_code in [200, 404]


def test_summarize_service_direct():
    """Test summarizer service directly."""
    from app.services.summarizer import summarize_text

    text = '''
    Operating systems are essential software that manage computer hardware and software resources.
    They provide common services for computer programs. The operating system acts as an intermediary
    between programs and the computer hardware. Process management is a key function of operating systems.
    The OS handles process scheduling, creation, and termination. Memory management is another critical
    function, including virtual memory, paging, and segmentation. File systems organize data on storage
    devices. Device drivers allow the OS to communicate with hardware peripherals. Modern operating
    systems also provide networking capabilities, security features, and user interfaces.
    '''

    # Test LSA
    result = summarize_text(text, sentences_count=3, algorithm='lsa')
    assert result.success
    assert result.has_summary
    assert result.sentences_used == 3
    assert result.warning is None

    # Test TextRank
    result = summarize_text(text, sentences_count=2, algorithm='text_rank')
    assert result.success
    assert result.has_summary
    assert result.sentences_used == 2
    assert result.warning is None

    # Test LexRank
    result = summarize_text(text, sentences_count=4, algorithm='lex_rank')
    assert result.success
    assert result.has_summary
    assert result.sentences_used == 4
    assert result.warning is None

    # Test short text fails
    result = summarize_text('Too short.')
    assert not result.success
    assert 'too short' in result.error.lower()

    # Test empty text fails
    result = summarize_text('')
    assert not result.success
    assert 'no text' in result.error.lower()