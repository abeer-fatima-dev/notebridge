# NoteBridge

NoteBridge is a cloud-ready academic knowledge management and intelligent search platform for students. It helps users organize course documents by subject, upload and extract text from study files, search extracted content, and generate local extractive summaries.

## Features

- User registration, password-based login, logout, and remember-me sessions
- Personal dashboards with subjects and recent document uploads
- Subject creation, renaming, deletion, and per-user subject isolation
- PDF, DOCX, and TXT document upload with a 20 MB size limit
- Text extraction from PDFs and DOCX files, plus encoding-aware TXT extraction
- PostgreSQL full-text search across extracted text, filenames, and subject names
- Subject filtering and live document-name/partial-text search suggestions
- LSA, TextRank, and LexRank extractive summarization
- Document viewing, downloading, and deletion
- Local filesystem storage for development and Azure Blob Storage for deployment
- Responsive light/dark themes with browser-persisted theme preference
- Unit and integration tests for authentication, subjects, uploads, search, and summaries

## Tech Stack

| Area | Technology |
|---|---|
| Backend | Python, Flask 3.0.3 |
| Authentication | Flask-Login 0.6.3, Werkzeug password hashing |
| Database | PostgreSQL, SQLAlchemy 2.0.32, Flask-SQLAlchemy 3.1.1 |
| Migrations | Flask-Migrate 4.0.7, Alembic |
| Forms and configuration | Flask-WTF 1.2.2, python-dotenv 1.0.1 |
| Document processing | PyMuPDF 1.28.2, python-docx 1.1.0 |
| Summarization | Sumy 0.11.0, NLTK 3.8.1, NumPy |
| Cloud storage | Azure Storage Blob SDK 12.24.0 |
| Production server | Gunicorn 22.0.0 |
| Testing | pytest 8.2.2, pytest-cov 5.0.0 |
| Frontend | Jinja templates, Bootstrap 5.3.2, Bootstrap Icons 1.11.1, custom CSS and JavaScript |

The PostgreSQL driver is `psycopg2-binary 2.9.13`. Werkzeug is also used for secure filenames and password hashing.

## Project Structure

```text
notebridge/
├── app/
│   ├── __init__.py                # Application factory and extension/blueprint registration
│   ├── config.py                  # Environment-based Flask configuration
│   ├── models.py                  # User, Subject, and Document SQLAlchemy models
│   ├── auth/
│   │   ├── routes.py              # Registration, login, logout, and session handling
│   │   └── models.py              # Flask-Login user loader
│   ├── subjects/
│   │   └── routes.py              # Subject list, create, rename, and delete routes
│   ├── documents/
│   │   └── routes.py              # Upload, view, download, summarize, and delete routes
│   ├── search/
│   │   └── routes.py              # Full-text search and live suggestion endpoints
│   ├── main/
│   │   └── routes.py              # Landing page and dashboard
│   ├── services/
│   │   ├── storage.py             # Local filesystem/Azure Blob Storage abstraction
│   │   ├── extractor.py           # PDF, DOCX, and TXT text extraction
│   │   ├── search_service.py      # PostgreSQL search and ILIKE fallback
│   │   └── summarizer.py          # Local LSA, TextRank, and LexRank summaries
│   ├── static/
│   │   ├── css/main.css           # Application styles
│   │   └── js/theme.js            # Light/dark theme persistence and switching
│   └── templates/                 # Jinja pages for auth, dashboard, subjects, documents, search, and errors
├── migrations/
│   ├── versions/
│   │   └── bdbfed30c7a0_initial_migration.py
│   │                              # Initial users, subjects, and documents schema
│   └── env.py                     # Flask-Migrate/Alembic environment
├── tests/
│   ├── conftest.py                # Flask test fixtures and SQLite test database setup
│   └── test_*.py                  # Authentication, subject, upload, search, and summary tests
├── uploads/                       # Local document storage used by STORAGE_MODE=local
├── .github/workflows/
│   └── azure-deploy.yml           # Azure build, test, login, and deployment workflow
├── .env.example                   # Development environment variable template
├── .env.production.example        # Azure production environment variable template
├── requirements.txt               # Python dependencies
├── run.py                         # Development entry point
├── wsgi.py                        # Gunicorn production entry point
└── AZURE_DEPLOYMENT_GUIDE.md      # Azure resource and deployment instructions
```

## Database Models

### `User`

| Field | Type | Notes |
|---|---|---|
| `id` | Integer | Primary key |
| `name` | String(100) | Required display name |
| `email` | String(120) | Required, unique, indexed |
| `password_hash` | String(256) | Required Werkzeug password hash |
| `created_at` | DateTime | Created automatically |

### `Subject`

| Field | Type | Notes |
|---|---|---|
| `id` | Integer | Primary key |
| `user_id` | Integer | Foreign key to `users.id`; indexed |
| `name` | String(100) | Required; unique within each user's subjects |
| `created_at` | DateTime | Created automatically |

### `Document`

| Field | Type | Notes |
|---|---|---|
| `id` | Integer | Primary key |
| `user_id` | Integer | Foreign key to `users.id`; indexed |
| `subject_id` | Integer | Foreign key to `subjects.id`; indexed |
| `filename` | String(256) | Required secure filename |
| `file_type` | String(20) | `pdf`, `docx`, or `txt` |
| `blob_path` | String(512) | Local relative path or Azure blob path |
| `extracted_text` | Text | Optional text used for search and summaries |
| `summary` | Text | Optional generated extractive summary |
| `search_vector` | Text | Stored search text/vector value |
| `uploaded_at` | DateTime | Created automatically |

Deleting a subject cascades to its documents. Document and subject operations are scoped to the authenticated user.

## Environment Variables

Variables in [`.env.example`](.env.example):

| Variable | Description |
|---|---|
| `FLASK_ENV` | Flask configuration mode: `development`, `production`, or `testing`. Use `development` locally. |
| `SECRET_KEY` | Secret used by Flask for sessions. Replace the example value with a private random value. |
| `DATABASE_URL` | PostgreSQL connection URL, for example `postgresql://<user>:<password>@localhost:5432/notebridge`. |
| `STORAGE_MODE` | `local` stores files in `uploads/`; `azure` stores files in Azure Blob Storage. |
| `AZURE_STORAGE_CONNECTION_STRING` | Azure Storage account connection string used only in `azure` storage mode. |
| `AZURE_STORAGE_CONTAINER` | Azure Blob container name; the production example uses `documents`. |

Do not commit a real `.env` or credentials. `.env.production.example` is a reference for Azure App Service application settings, including the optional `APPLICATIONINSIGHTS_CONNECTION_STRING`.

## Run Locally on Windows

### 1. Create the project virtual environment

Open PowerShell in the project root:

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks script activation, enable it for the current process:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
```

### 2. Create a PostgreSQL database

Install PostgreSQL on Windows and start its service. In `psql`, create a local login and database:

```sql
CREATE USER notebridge_user WITH PASSWORD 'replace-with-a-local-password';
CREATE DATABASE notebridge OWNER notebridge_user;
```

If PostgreSQL is already configured, you may use an existing database user instead.

### 3. Create the local environment file

```powershell
Copy-Item .env.example .env
```

Set `.env` for your local database and keep local storage enabled:

```dotenv
FLASK_ENV=development
SECRET_KEY=replace-with-a-private-local-secret
DATABASE_URL=postgresql://notebridge_user:replace-with-a-local-password@localhost:5432/notebridge
STORAGE_MODE=local
AZURE_STORAGE_CONNECTION_STRING=
AZURE_STORAGE_CONTAINER=documents
```

The Flask configuration loads `.env` automatically through `python-dotenv`.

### 4. Apply database migrations

```powershell
python -m flask db upgrade
```

### 5. Start the development server

```powershell
python run.py
```

Open `http://127.0.0.1:5000`. You can also start it through Flask:

```powershell
python -m flask run
```

The application rejects PDF, DOCX, and TXT uploads over 20 MB and requires a subject before a document can be uploaded.

### 6. Run tests

```powershell
pytest
```

The test configuration uses an in-memory SQLite database, so the test suite does not require the local PostgreSQL database.

## Cloud Architecture and Deployment

The production deployment uses Azure App Service to run the Flask/WSGI application, Azure Database for PostgreSQL Flexible Server for persistent data, and Azure Blob Storage for uploaded files.

```text
GitHub main branch
      │
      ▼
GitHub Actions: azure-deploy.yml
      │  checkout → Python 3.11 → pip install → pytest
      ▼
Azure App Service
      │
      ├── PostgreSQL Flexible Server (DATABASE_URL, SSL required)
      └── Blob Storage container (STORAGE_MODE=azure)
```

- `.github/workflows/azure-deploy.yml` runs on pushes to `main` and by manual `workflow_dispatch`.
- The workflow installs Python 3.11 dependencies, runs `pytest --tb=short`, logs in with the `AZURE_CREDENTIALS` GitHub secret, and deploys to the configured App Service.
- The deployment uses the workflow values `notebridge-app` and `notebridge-rg` by default; change those placeholders in the workflow to your Azure resource names.
- App Service starts the package with `gunicorn --bind=0.0.0.0 --workers=4 --timeout=120 wsgi:app`.
- `wsgi.py` selects the `production` Flask configuration by default and loads application settings from App Service environment variables.
- PostgreSQL should use `?sslmode=require` in `DATABASE_URL`.
- Azure Blob Storage should be private, with `STORAGE_MODE=azure`, the storage connection string, and the container name configured in App Service.
- Database migrations must be applied separately after deployment with `python -m flask db upgrade`.

Create the Azure resources and configure application settings, secrets, migrations, and verification by following [AZURE_DEPLOYMENT_GUIDE.md](AZURE_DEPLOYMENT_GUIDE.md). Never store real passwords or Azure connection strings in the repository.
