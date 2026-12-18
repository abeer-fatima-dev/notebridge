"""
Pytest configuration and fixtures for NoteBridge tests.
"""
import os
import sys
import pytest

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


@pytest.fixture(scope='session')
def app():
    """Create application for testing."""
    from app import create_app
    app = create_app('testing')
    return app


@pytest.fixture(scope='session')
def client(app):
    """Create test client."""
    return app.test_client()


@pytest.fixture(scope='function')
def db(app):
    """Create database for each test."""
    from app import db as _db
    with app.app_context():
        _db.create_all()
        yield _db
        _db.drop_all()


@pytest.fixture(scope='function')
def user(db):
    """Create a test user."""
    from app.models import User
    user = User(name='Test User', email='test@example.com')
    user.set_password('password123')
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture(scope='function')
def logged_in_client(client, user):
    """Log in a test client."""
    client.post('/auth/login', data={
        'email': 'test@example.com',
        'password': 'password123'
    }, follow_redirects=True)
    return client


@pytest.fixture(scope='function')
def subject(db, user):
    """Create a test subject."""
    from app.models import Subject
    subject = Subject(user_id=user.id, name='Test Subject')
    db.session.add(subject)
    db.session.commit()
    return subject


@pytest.fixture(scope='function')
def document(db, user, subject):
    """Create a test document with extracted text."""
    from app.models import Document
    doc = Document(
        user_id=user.id,
        subject_id=subject.id,
        filename='test.txt',
        file_type='txt',
        blob_path='test.txt',
        extracted_text='This is a test document with some content for testing search and summarization.'
    )
    db.session.add(doc)
    db.session.commit()
    return doc