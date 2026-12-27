from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password, verify_password
from app.models.article import Article
from app.models.category import Category
from app.models.comment import Comment
from app.models.resource import StudyResource
from app.models.user import User
from app.utils.slug import estimate_reading_time

SEED_CATEGORIES = [
    {
        "name": "Python",
        "slug": "python",
        "description": "Clean Python idioms, typing, asyncio, and backend engineering.",
        "color": "#3b82f6",
        "icon": "terminal",
    },
    {
        "name": "FastAPI",
        "slug": "fastapi",
        "description": "High-performance REST APIs, Pydantic v2, and JWT authentication.",
        "color": "#10b981",
        "icon": "zap",
    },
    {
        "name": "Next.js & React",
        "slug": "nextjs-react",
        "description": "App Router architecture, TypeScript patterns, and modern UI engineering.",
        "color": "#06b6d4",
        "icon": "atom",
    },
    {
        "name": "PostgreSQL",
        "slug": "postgresql",
        "description": "Schema design, indexing strategies, joins, and query tuning.",
        "color": "#8b5cf6",
        "icon": "database",
    },
    {
        "name": "System Design",
        "slug": "system-design",
        "description": "Scalability, caching, rate limiting, and distributed architectures.",
        "color": "#f59e0b",
        "icon": "layers",
    },
    {
        "name": "Interview Prep",
        "slug": "interview-prep",
        "description": "DSA patterns, SQL questions, backend interviews, and mock rubrics.",
        "color": "#ec4899",
        "icon": "briefcase",
    },
]

SEED_ARTICLES = [
    {
        "title": "Building Production REST APIs with FastAPI & PostgreSQL",
        "slug": "production-rest-apis-fastapi-postgresql",
        "category_slug": "fastapi",
        "content_type": "tutorial",
        "tags_csv": "FastAPI, Python, PostgreSQL, REST API",
        "summary": "Structure scalable FastAPI routers, validate requests with Pydantic v2, and wire SQLAlchemy 2.0 sessions with clean error handling.",
        "views_count": 1480,
        "likes_count": 134,
        "days_ago": 1,
        "content": """## Why Structure Matters

FastAPI makes shipping your first endpoint effortless, but real-world platforms need clean separation between **routers**, **schemas**, **models**, and **security dependencies**.

### 1. Dependency Injection for Auth & DB

```python
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.dependencies import require_admin
from app.database.session import get_db

router = APIRouter(prefix="/articles")

@router.post("")
def create_article(
    payload: ArticleCreate,
    admin = Depends(require_admin),
    db: Session = Depends(get_db),
):
    ...
```

### 2. PostgreSQL + SQLite Portability

Using SQLAlchemy 2.0 typed `Mapped[...]` columns keeps your schema expressive and portable across PostgreSQL in production and SQLite during fast local testing.

### Key Takeaways
- Keep Pydantic validation schemas separate from ORM models.
- Return consistent pagination envelopes for frontend feeds.
- Protect mutating endpoints with reusable FastAPI dependencies.""",
    },
    {
        "title": "Top 25 Backend & SQL Interview Questions (With Crisp Answers)",
        "slug": "top-25-backend-sql-interview-questions",
        "category_slug": "interview-prep",
        "content_type": "interview-prep",
        "tags_csv": "Interview Prep, SQL, Backend, System Design",
        "summary": "A focused revision sheet covering database indexing, ACID transactions, JWT vs sessions, HTTP idempotency, and common SQL queries.",
        "views_count": 1920,
        "likes_count": 215,
        "days_ago": 2,
        "content": """## Database & SQL Essentials

### Q1. What is the difference between `WHERE` and `HAVING`?
- `WHERE` filters individual rows **before** aggregation (`GROUP BY`).
- `HAVING` filters grouped results **after** aggregation.

### Q2. Explain Composite Index Column Ordering
In PostgreSQL, a composite index on `(status, published_at)` efficiently serves queries filtering on `status` alone or `(status, published_at)`, because B-Tree indexes are ordered left-to-right.

### Q3. Find the Second Highest Salary
```sql
SELECT MAX(salary) AS second_highest
FROM employees
WHERE salary < (SELECT MAX(salary) FROM employees);
```

## API & Auth Questions

### Q4. JWT vs Server-Side Sessions
- **JWT**: Stateless, compact, easy to scale horizontally; harder to revoke before expiry without a blocklist.
- **Sessions**: Instant server-side revocation; requires shared store (e.g., Redis) across multiple servers.

### Q5. What Makes `PUT` Idempotent?
Sending the exact same `PUT` request multiple times leaves the resource in the same final state, unlike `POST` which may create duplicate records.""",
    },
    {
        "title": "Next.js App Router: Clean Architecture & Dark/Light Theming",
        "slug": "nextjs-app-router-clean-architecture-theming",
        "category_slug": "nextjs-react",
        "content_type": "tutorial",
        "tags_csv": "Next.js, React, TypeScript, Tailwind CSS",
        "summary": "Organize a decoupled Next.js frontend that talks to FastAPI with typed services, zero-flash dark/light themes, and responsive layouts.",
        "views_count": 1120,
        "likes_count": 98,
        "days_ago": 3,
        "content": """## Decoupled Full-Stack Frontend

Keeping your **Next.js frontend** in its own repository/folder lets teams deploy UI and API independently with a clean HTTP contract.

### Typed API Wrapper
```typescript
const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}
```

### Zero-Flash Dark/Light Theme
Apply the saved theme class (`dark` or light) in a tiny inline `<script>` inside `<head>` before React hydrates so users never see a white/dark flash on reload.""",
    },
    {
        "title": "PostgreSQL Schema Design: Indexes, Foreign Keys & Constraints",
        "slug": "postgresql-schema-design-indexes-constraints",
        "category_slug": "postgresql",
        "content_type": "article",
        "tags_csv": "PostgreSQL, Database, SQLAlchemy, Indexing",
        "summary": "Design relational schemas that enforce invariants at the database layer using cascading deletes, unique slugs, and targeted indexes.",
        "views_count": 890,
        "likes_count": 76,
        "days_ago": 4,
        "content": """## Let PostgreSQL Protect Your Data

Application code can have race conditions, but database constraints are always atomic.

### Cascading Deletes for Comments
```sql
CREATE TABLE comments (
  id SERIAL PRIMARY KEY,
  article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
  author_name VARCHAR(100) NOT NULL,
  content TEXT NOT NULL,
  is_approved BOOLEAN NOT NULL DEFAULT TRUE
);
```

### Use `SET NULL` for Categories
When an admin deletes a category, articles and study resources remain safe and simply become uncategorized instead of being wiped out.""",
    },
    {
        "title": "System Design Crash Course: Caching, Rate Limiting & Queues",
        "slug": "system-design-crash-course-caching-rate-limiting",
        "category_slug": "system-design",
        "content_type": "interview-prep",
        "tags_csv": "System Design, Caching, Scalability, Architecture",
        "summary": "Understand the three highest-leverage patterns for scaling web platforms from 100 users to 100,000 requests per second.",
        "views_count": 1345,
        "likes_count": 122,
        "days_ago": 5,
        "content": """## 1. Cache-Aside Pattern
1. Check cache for key.
2. On miss, query PostgreSQL.
3. Store result in cache with a sensible TTL.
4. Invalidate or update cache on writes.

## 2. Rate Limiting
Protect auth and upload endpoints with fixed-window or token-bucket limits keyed by client IP.

## 3. Asynchronous Queues
Move slow tasks (emails, thumbnails, PDF processing) off the request/response path so p99 latency stays fast.""",
    },
    {
        "title": "Modern Python Typing & Async Patterns for Cleaner Backends",
        "slug": "modern-python-typing-async-patterns",
        "category_slug": "python",
        "content_type": "article",
        "tags_csv": "Python, Typing, Async, Clean Code",
        "summary": "Write maintainable Python APIs using `Optional`, `Path`, dataclasses, structured exceptions, and clear module boundaries.",
        "views_count": 760,
        "likes_count": 68,
        "days_ago": 6,
        "content": """## Safe File Handling with `pathlib`

Always sanitize user-uploaded filenames and verify resolved paths stay inside your upload directory:

```python
from pathlib import Path

safe_name = Path(uploaded_filename).name
dest = (upload_dir / f"{uuid4().hex}{Path(safe_name).suffix.lower()}").resolve()
assert upload_dir in dest.parents
```

This completely prevents path traversal attacks like `../../etc/passwd`.""",
    },
]

SEED_RESOURCES = [
    {
        "title": "FastAPI Production Checklist",
        "slug": "fastapi-production-checklist",
        "category_slug": "fastapi",
        "resource_type": "cheatsheet",
        "original_filename": "fastapi-production-checklist.md",
        "stored_filename": "seed-fastapi-checklist.md",
        "content_type": "text/markdown",
        "description": "Ready-to-use deployment checklist covering Pydantic v2 validation, JWT auth, CORS, rate limiting, and health probes.",
        "downloads_count": 84,
        "body": """# FastAPI Production Checklist

- [ ] Separate routers, schemas, models, and security helpers.
- [ ] Validate all inputs with Pydantic v2.
- [ ] Store secrets in environment variables.
- [ ] Use bcrypt password hashing and signed JWT tokens.
- [ ] Protect admin routes with `require_admin`.
- [ ] Validate file uploads (extension allowlist, size limit, UUID filenames).
- [ ] Configure strict CORS origins in production.
- [ ] Add automated pytest coverage for public and admin APIs.
""",
    },
    {
        "title": "SQL & Backend Interview Prep Pack",
        "slug": "sql-backend-interview-prep-pack",
        "category_slug": "interview-prep",
        "resource_type": "interview-prep",
        "original_filename": "sql-backend-interview-pack.md",
        "stored_filename": "seed-sql-interview-pack.md",
        "content_type": "text/markdown",
        "description": "High-yield SQL queries, normalization notes, indexing rules, and backend system design talking points.",
        "downloads_count": 142,
        "body": """# SQL & Backend Interview Prep Pack

## High-Yield Topics
1. Joins (INNER, LEFT, RIGHT, FULL OUTER, SELF)
2. Window Functions (`ROW_NUMBER`, `RANK`, `DENSE_RANK`, `LAG`, `LEAD`)
3. Indexes (B-Tree, Hash, GIN, Composite Left-Prefix Rule)
4. ACID Transactions & Isolation Levels
5. REST API Design, Status Codes & Idempotency
6. Authentication (JWT, OAuth2, RBAC)
7. Caching & Rate Limiting Strategies
""",
    },
    {
        "title": "PostgreSQL Indexing Study Notes",
        "slug": "postgresql-indexing-study-notes",
        "category_slug": "postgresql",
        "resource_type": "notes",
        "original_filename": "postgresql-indexing-notes.md",
        "stored_filename": "seed-postgresql-indexing.md",
        "content_type": "text/markdown",
        "description": "Concise notes on EXPLAIN ANALYZE, composite indexes, partial indexes, and avoiding N+1 ORM queries.",
        "downloads_count": 67,
        "body": """# PostgreSQL Indexing Notes

## Inspect Queries
```sql
EXPLAIN ANALYZE
SELECT id, title FROM articles
WHERE status = 'published'
ORDER BY published_at DESC
LIMIT 10;
```

## Composite Index Ordering
Put equality predicates first and sort/range columns after.

## Partial Indexes
```sql
CREATE INDEX idx_published_articles
ON articles (published_at DESC)
WHERE status = 'published';
```
""",
    },
    {
        "title": "System Design Architecture Template",
        "slug": "system-design-architecture-template",
        "category_slug": "system-design",
        "resource_type": "template",
        "original_filename": "system-design-template.txt",
        "stored_filename": "seed-system-design-template.txt",
        "content_type": "text/plain",
        "description": "A structured worksheet for sketching requirements, capacity estimates, API endpoints, database schema, and bottlenecks.",
        "downloads_count": 53,
        "body": """SYSTEM DESIGN INTERVIEW WORKSHEET
=================================

1. Functional Requirements:
   - Core user journeys
   - Admin / moderation flows

2. Non-Functional Requirements:
   - Latency targets, availability, consistency, security

3. Capacity & Storage Estimates:
   - Read/write ratio, DAU, storage growth

4. High-Level API Contract:
   - Endpoints, pagination, auth rules

5. Data Model & Caching:
   - Tables, indexes, constraints, TTL strategy

6. Bottlenecks & Trade-offs:
   - Single points of failure, horizontal scaling, observability
""",
    },
]


def seed_database(db: Session) -> None:
    try:
        _seed_database_inner(db)
    except IntegrityError:
        db.rollback()


def _seed_database_inner(db: Session) -> None:
    settings = get_settings()

    # 1. Admin account (/admin)
    target_email = settings.DEFAULT_ADMIN_EMAIL.strip().lower()
    target_username = settings.DEFAULT_ADMIN_USERNAME.strip().lower()
    target_name = settings.DEFAULT_ADMIN_NAME.strip()
    admin = (
        db.query(User).filter(User.email == target_email).first()
        or db.query(User).filter(User.username == target_username).first()
        or db.query(User).filter(User.role == "admin").first()
    )
    if not admin:
        admin = User(
            email=target_email,
            username=target_username,
            full_name=target_name,
            hashed_password=hash_password(settings.DEFAULT_ADMIN_PASSWORD),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.flush()
    else:
        changed = False
        if admin.email != target_email:
            admin.email = target_email
            changed = True
        if admin.full_name != target_name and target_name:
            admin.full_name = target_name
            changed = True
        if admin.role != "admin":
            admin.role = "admin"
            changed = True
        if not verify_password(settings.DEFAULT_ADMIN_PASSWORD, admin.hashed_password):
            admin.hashed_password = hash_password(settings.DEFAULT_ADMIN_PASSWORD)
            changed = True
        if changed:
            db.flush()

    # 2. Categories
    cats_by_slug: dict[str, Category] = {}
    for item in SEED_CATEGORIES:
        cat = db.query(Category).filter(Category.slug == item["slug"]).first()
        if not cat:
            cat = Category(**item)
            db.add(cat)
            db.flush()
        cats_by_slug[cat.slug] = cat

    # 3. Articles & sample visitor comments
    if db.query(Article).count() == 0:
        now = datetime.now(timezone.utc)
        for item in SEED_ARTICLES:
            pub = now - timedelta(days=item["days_ago"])
            cat = cats_by_slug.get(item["category_slug"])
            article = Article(
                title=item["title"],
                slug=item["slug"],
                summary=item["summary"],
                content=item["content"],
                content_type=item["content_type"],
                tags_csv=item["tags_csv"],
                status="published",
                reading_time_minutes=estimate_reading_time(item["content"]),
                views_count=item["views_count"],
                likes_count=item["likes_count"],
                author_id=admin.id,
                category_id=cat.id if cat else None,
                published_at=pub,
                created_at=pub,
                updated_at=pub,
            )
            db.add(article)
            db.flush()

            if item["slug"] == "top-25-backend-sql-interview-questions":
                db.add(
                    Comment(
                        article_id=article.id,
                        author_name="Rohan Mehta",
                        content="Bookmarked this before my backend interview — the composite index explanation is super clear!",
                        is_approved=True,
                    )
                )
            elif item["slug"] == "production-rest-apis-fastapi-postgresql":
                db.add(
                    Comment(
                        article_id=article.id,
                        author_name="Priya Sharma",
                        content="Love that visitors can read and download notes without having to register first.",
                        is_approved=True,
                    )
                )

    # 4. Downloadable Study Resources
    upload_dir = Path(settings.UPLOAD_DIR).resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    if db.query(StudyResource).count() == 0:
        for item in SEED_RESOURCES:
            dest = upload_dir / item["stored_filename"]
            raw = item["body"].encode("utf-8")
            if not dest.exists():
                dest.write_bytes(raw)
            cat = cats_by_slug.get(item["category_slug"])
            db.add(
                StudyResource(
                    title=item["title"],
                    slug=item["slug"],
                    description=item["description"],
                    resource_type=item["resource_type"],
                    original_filename=item["original_filename"],
                    stored_filename=item["stored_filename"],
                    content_type=item["content_type"],
                    file_data=raw,
                    file_size_bytes=len(raw),
                    downloads_count=item["downloads_count"],
                    is_published=True,
                    category_id=cat.id if cat else None,
                    uploaded_by_id=admin.id,
                )
            )
    else:
        # Ensure seed files exist in DB (file_data) and on disk after cold starts
        seed_map = {item["stored_filename"]: item["body"].encode("utf-8") for item in SEED_RESOURCES}
        existing_seeds = (
            db.query(StudyResource)
            .filter(StudyResource.stored_filename.in_(list(seed_map.keys())))
            .all()
        )
        for existing in existing_seeds:
            raw = seed_map[existing.stored_filename]
            if existing.file_data is None:
                existing.file_data = raw
            dest = upload_dir / existing.stored_filename
            if not dest.exists():
                try:
                    dest.write_bytes(raw)
                except OSError:
                    pass

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
