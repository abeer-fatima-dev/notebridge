"""
Tests for authentication: register, login, logout.
"""
import pytest


def test_register_get(client):
    """Test register page loads."""
    response = client.get('/auth/register')
    assert response.status_code == 200
    assert b'Create Account' in response.data


def test_register_post_success(client, db):
    """Test successful registration."""
    response = client.post('/auth/register', data={
        'name': 'New User',
        'email': 'newuser@example.com',
        'password': 'password123',
        'confirm_password': 'password123'
    }, follow_redirects=True)

    assert response.status_code == 200
    assert b'Registration successful' in response.data

    # Verify user in database
    from app.models import User
    user = User.query.filter_by(email='newuser@example.com').first()
    assert user is not None
    assert user.name == 'New User'
    assert user.check_password('password123')


def test_register_duplicate_email(client, user):
    """Test registration with existing email fails."""
    response = client.post('/auth/register', data={
        'name': 'Another User',
        'email': 'test@example.com',  # Already exists
        'password': 'password123',
        'confirm_password': 'password123'
    }, follow_redirects=True)

    assert response.status_code == 200
    assert b'Email already registered' in response.data


def test_register_password_mismatch(client):
    """Test registration with mismatched passwords fails."""
    response = client.post('/auth/register', data={
        'name': 'User',
        'email': 'user@example.com',
        'password': 'password123',
        'confirm_password': 'different'
    }, follow_redirects=True)

    assert response.status_code == 200
    assert b'Passwords do not match' in response.data


def test_register_short_password(client):
    """Test registration with too short password fails."""
    response = client.post('/auth/register', data={
        'name': 'User',
        'email': 'user@example.com',
        'password': 'short',
        'confirm_password': 'short'
    }, follow_redirects=True)

    assert response.status_code == 200
    assert b'at least 8 characters' in response.data


def test_login_get(client):
    """Test login page loads."""
    response = client.get('/auth/login')
    assert response.status_code == 200
    assert b'Login to NoteBridge' in response.data


def test_login_post_success(client, user):
    """Test successful login."""
    response = client.post('/auth/login', data={
        'email': 'test@example.com',
        'password': 'password123'
    }, follow_redirects=True)

    assert response.status_code == 200
    assert b'Dashboard' in response.data


def test_login_wrong_password(client, user):
    """Test login with wrong password fails."""
    response = client.post('/auth/login', data={
        'email': 'test@example.com',
        'password': 'wrongpassword'
    }, follow_redirects=True)

    assert response.status_code == 200
    assert b'Invalid email or password' in response.data


def test_login_nonexistent_user(client, db):
    """Test login with nonexistent user fails."""
    response = client.post('/auth/login', data={
        'email': 'nonexistent@example.com',
        'password': 'password123'
    }, follow_redirects=True)

    assert response.status_code == 200
    assert b'Invalid email or password' in response.data


def test_logout(logged_in_client):
    """Test logout."""
    response = logged_in_client.get('/auth/logout', follow_redirects=True)
    assert response.status_code == 200
    assert b'logged out' in response.data.lower()
    assert b'Login' in response.data


def test_protected_routes_redirect_anonymous(client):
    """Test protected routes redirect to login."""
    protected_routes = [
        '/dashboard',
        '/subjects/',
        '/documents/upload',
        '/search/',
    ]
    for route in protected_routes:
        response = client.get(route, follow_redirects=True)
        assert response.status_code == 200
        assert b'Login' in response.data


def test_protected_routes_accessible_authenticated(logged_in_client, subject):
    """Test protected routes accessible when logged in."""
    protected_routes = [
        '/dashboard',
        '/subjects/',
        '/search/',
    ]
    for route in protected_routes:
        response = logged_in_client.get(route)
        assert response.status_code == 200
        assert b'Login' not in response.data or b'Logout' in response.data

    # /documents/upload requires a subject to exist
    response = logged_in_client.get('/documents/upload')
    assert response.status_code == 200