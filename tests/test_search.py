"""
Tests for full-text search functionality.
"""
import pytest


def test_search_page_loads(logged_in_client):
    """Test search page loads."""
    response = logged_in_client.get('/search/')
    assert response.status_code == 200
    assert b'Search Your Documents' in response.data


def test_search_suggestions_match_partial_words(logged_in_client, document):
    """Navbar suggestions should find documents before a full word is entered."""
    response = logged_in_client.get('/search/suggestions?q=test')

    assert response.status_code == 200
    suggestions = response.get_json()['suggestions']
    assert suggestions
    assert suggestions[0]['filename'] == 'test.txt'
    assert suggestions[0]['subject'] == document.subject.name
    assert suggestions[0]['url'] == f'/documents/{document.id}/view'


def test_search_suggestions_require_login(client):
    """Live suggestions should be available only to authenticated users."""
    response = client.get('/search/suggestions?q=test')

    assert response.status_code == 302


def test_search_empty_query(logged_in_client):
    """Test search with empty query shows empty state."""
    response = logged_in_client.get('/search/?q=')
    assert response.status_code == 200
    assert b'Search Your Documents' in response.data


def test_search_finds_document(logged_in_client, document):
    """Test search finds document by keyword."""
    response = logged_in_client.get('/search/?q=testing')
    assert response.status_code == 200
    assert b'test.txt' in response.data
    assert b'testing' in response.data.lower()


def test_search_finds_documents_by_subject_name(logged_in_client, subject, document):
    """Searching a subject name should return its documents."""
    response = logged_in_client.get(f'/search/?q={subject.name}')

    assert response.status_code == 200
    assert b'test.txt' in response.data
    assert subject.name.encode() in response.data


def test_search_finds_partial_word(logged_in_client, document):
    """Test search finds partial matches."""
    response = logged_in_client.get('/search/?q=test')
    assert response.status_code == 200
    assert b'test.txt' in response.data


def test_search_no_results(logged_in_client):
    """Test search with no matches."""
    response = logged_in_client.get('/search/?q=nonexistentword')
    assert response.status_code == 200
    assert b'No results found' in response.data


def test_search_subject_filter(logged_in_client, subject, document):
    """Test search with subject filter."""
    response = logged_in_client.get(f'/search/?q=testing&subject_id={subject.id}')
    assert response.status_code == 200
    assert b'test.txt' in response.data


def test_search_subject_filter_excludes(logged_in_client, db, subject, document):
    """Test search with subject filter excludes other subjects."""
    from app.models import Subject
    # Create another subject
    other_subject = Subject(user_id=document.user_id, name='Other Subject')
    db.session.add(other_subject)
    db.session.commit()

    response = logged_in_client.get(f'/search/?q=testing&subject_id={other_subject.id}')
    assert response.status_code == 200
    assert b'No results found' in response.data


def test_search_case_insensitive(logged_in_client, document):
    """Test search is case insensitive."""
    response = logged_in_client.get('/search/?q=TESTING')
    assert response.status_code == 200
    assert b'test.txt' in response.data

    response = logged_in_client.get('/search/?q=Testing')
    assert response.status_code == 200
    assert b'test.txt' in response.data


def test_search_isolation_between_users(client, db, document):
    """Test search only returns current user's documents."""
    from app.models import User
    # Create second user
    user2 = User(name='User2', email='user2@example.com')
    user2.set_password('password123')
    db.session.add(user2)
    db.session.commit()

    # Log in as user2
    client.post('/auth/login', data={
        'email': 'user2@example.com',
        'password': 'password123'
    }, follow_redirects=True)

    # Search should not find user1's document
    response = client.get('/search/?q=testing')
    assert response.status_code == 200
    assert b'No results found' in response.data


def test_search_multiple_documents(logged_in_client, db, subject):
    """Test search across multiple documents."""
    from app.models import Document

    # Add more documents
    doc1 = Document(
        user_id=1, subject_id=subject.id,
        filename='os_notes.txt', file_type='txt', blob_path='os.txt',
        extracted_text='Operating systems manage processes and memory.'
    )
    doc2 = Document(
        user_id=1, subject_id=subject.id,
        filename='algo_notes.txt', file_type='txt', blob_path='algo.txt',
        extracted_text='Algorithms include sorting and searching techniques.'
    )
    doc3 = Document(
        user_id=1, subject_id=subject.id,
        filename='network.txt', file_type='txt', blob_path='net.txt',
        extracted_text='Network protocols like TCP/IP and HTTP.'
    )
    db.session.add_all([doc1, doc2, doc3])
    db.session.commit()

    # Search for 'operating'
    response = logged_in_client.get('/search/?q=operating')
    assert response.status_code == 200
    assert b'os_notes.txt' in response.data

    # Search for 'algorithm' or 'sorting'
    response = logged_in_client.get('/search/?q=sorting')
    assert response.status_code == 200
    assert b'algo_notes.txt' in response.data

    # Search for 'network'
    response = logged_in_client.get('/search/?q=protocol')
    assert response.status_code == 200
    assert b'network.txt' in response.data


def test_search_snippet_highlighting(logged_in_client, document):
    """Test search results show snippets."""
    response = logged_in_client.get('/search/?q=content')
    assert response.status_code == 200
    # Check for snippet with search term
    assert b'content' in response.data.lower()


def test_search_requires_login(client):
    """Test search requires authentication."""
    response = client.get('/search/', follow_redirects=True)
    assert response.status_code == 200
    assert b'Login' in response.data