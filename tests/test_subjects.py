"""
Tests for subjects CRUD operations.
"""
import pytest


def test_list_subjects_empty(logged_in_client):
    """Test subject list when empty."""
    response = logged_in_client.get('/subjects/')
    assert response.status_code == 200
    assert b'No Subjects Yet' in response.data


def test_create_subject_get(logged_in_client):
    """Test create subject page loads."""
    response = logged_in_client.get('/subjects/create')
    assert response.status_code == 200
    assert b'Create New Subject' in response.data


def test_create_subject_post(logged_in_client):
    """Test create subject successfully."""
    response = logged_in_client.post('/subjects/create', data={
        'name': 'New Subject'
    }, follow_redirects=True)

    assert response.status_code == 200
    assert b'Subject created successfully' in response.data
    assert b'New Subject' in response.data


def test_create_subject_duplicate(logged_in_client, subject):
    """Test create subject with duplicate name fails."""
    response = logged_in_client.post('/subjects/create', data={
        'name': 'Test Subject'
    }, follow_redirects=True)

    assert response.status_code == 200
    assert b'already exists' in response.data


def test_create_subject_empty_name(logged_in_client):
    """Test create subject with empty name fails."""
    response = logged_in_client.post('/subjects/create', data={
        'name': ''
    }, follow_redirects=True)

    assert response.status_code == 200
    assert b'required' in response.data


def test_rename_subject(logged_in_client, subject):
    """Test rename subject."""
    response = logged_in_client.get(f'/subjects/{subject.id}/rename')
    assert response.status_code == 200
    assert b'Rename Subject' in response.data

    response = logged_in_client.post(f'/subjects/{subject.id}/rename', data={
        'name': 'Renamed Subject'
    }, follow_redirects=True)

    assert response.status_code == 200
    assert b'Subject renamed successfully' in response.data
    assert b'Renamed Subject' in response.data


def test_rename_subject_duplicate(logged_in_client, subject):
    """Test rename to duplicate name fails."""
    from app.models import Subject
    other = Subject(user_id=1, name='Other Subject')
    from app import db
    db.session.add(other)
    db.session.commit()

    response = logged_in_client.post(f'/subjects/{subject.id}/rename', data={
        'name': 'Other Subject'
    }, follow_redirects=True)

    assert response.status_code == 200
    assert b'already exists' in response.data


def test_delete_subject(logged_in_client, subject):
    """Test delete subject."""
    response = logged_in_client.post(f'/subjects/{subject.id}/delete', follow_redirects=True)
    assert response.status_code == 200
    assert b'Subject and its documents deleted' in response.data
    assert b'Test Subject' not in response.data


def test_delete_subject_cascades_documents(logged_in_client, subject, document):
    """Test deleting subject also deletes its documents."""
    doc_id = document.id
    response = logged_in_client.post(f'/subjects/{subject.id}/delete', follow_redirects=True)
    assert response.status_code == 200

    # Verify document is also deleted
    from app.models import Document
    deleted_doc = Document.query.get(doc_id)
    assert deleted_doc is None


def test_subject_isolation(client, db, subject):
    """Test users only see their own subjects."""
    from app.models import User
    user2 = User(name='User2', email='user2@example.com')
    user2.set_password('password123')
    db.session.add(user2)
    db.session.commit()

    # User2 creates their own subject
    from app.models import Subject
    user2_subject = Subject(user_id=user2.id, name='User2 Subject')
    db.session.add(user2_subject)
    db.session.commit()

    # Log in as user2
    client.post('/auth/login', data={
        'email': 'user2@example.com',
        'password': 'password123'
    }, follow_redirects=True)

    # User2 should not see user1's subject
    response = client.get('/subjects/')
    assert response.status_code == 200
    assert b'Test Subject' not in response.data
    assert b'User2 Subject' in response.data


def test_subject_requires_login(client):
    """Test subjects require authentication."""
    response = client.get('/subjects/', follow_redirects=True)
    assert response.status_code == 200
    assert b'Login' in response.data