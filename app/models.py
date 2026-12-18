"""
Database models for NoteBridge.

Defines User, Subject, and Document models with relationships.
Uses SQLAlchemy ORM with Flask-SQLAlchemy.
"""
from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from app import db


class User(UserMixin, db.Model):
    """User model for authentication."""
    __tablename__ = 'users'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    subjects = db.relationship('Subject', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    documents = db.relationship('Document', backref='user', lazy='dynamic', cascade='all, delete-orphan')

    def set_password(self, password):
        """Hash and set password."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Check if provided password matches hash."""
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.email}>'


class Subject(db.Model):
    """Subject model for organizing documents."""
    __tablename__ = 'subjects'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    documents = db.relationship('Document', backref='subject', lazy='dynamic', cascade='all, delete-orphan')

    # Ensure unique subject names per user
    __table_args__ = (
        db.UniqueConstraint('user_id', 'name', name='uq_user_subject_name'),
    )

    def __repr__(self):
        return f'<Subject {self.name}>'


class Document(db.Model):
    """Document model for uploaded files."""
    __tablename__ = 'documents'

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('subjects.id'), nullable=False, index=True)
    filename = db.Column(db.String(256), nullable=False)
    file_type = db.Column(db.String(20), nullable=False)  # pdf, docx, txt
    blob_path = db.Column(db.String(512), nullable=False)  # Path in storage (local or Azure)
    extracted_text = db.Column(db.Text, nullable=True)  # Full extracted text for search
    summary = db.Column(db.Text, nullable=True)  # Generated summary
    search_vector = db.Column(db.Text, nullable=True)  # tsvector for full-text search (as text for simplicity)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self):
        return f'<Document {self.filename}>'