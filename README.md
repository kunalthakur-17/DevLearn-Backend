# DevLearn Backend (FastAPI + PostgreSQL)

Standalone REST API for the **DevLearn** educational blogging platform.

## Features
- Public access (no registration required) to tutorials, technical articles, interview prep guides, and downloadable study resources.
- Visitor commenting with admin moderation (`is_approved`).
- Full-text search and filtering by category, content type (`tutorial`, `article`, `interview-prep`), and resource type.
- Secure JWT authentication & admin authorization for `/admin` management.
- Safe multipart file uploads & downloads (UUID storage names, extension allowlist, size limit, path-traversal protection).
- PostgreSQL ready via `DATABASE_URL` (defaults to local SQLite for effortless quick start).

## Default Admin Account
- **Email**: `admin@devlearn.dev`
- **Password**: `Admin@123`

## Local Setup

```bash
python -m venv .venv
.\.venv\Scripts\activate
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Swagger UI: `http://localhost:8000/docs`

## Run Tests

```bash
pytest -v
```
