import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/expense_tracker",
)

# Managed Postgres providers (Neon, Render, Railway) hand out URLs as
# postgres:// or postgresql:// — rewrite to the psycopg3 driver SQLAlchemy needs.
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len("postgres://"):]
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = "postgresql+psycopg://" + DATABASE_URL[len("postgresql://"):]

engine = create_engine(
    DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
    # Small by default because production is serverless: every Vercel instance
    # gets its own pool, so 25+50 per instance could exhaust the Supabase
    # pooler's connection cap under a burst. A long-running server (local dev,
    # a VM) can raise these via env if it ever needs more concurrency.
    pool_size=int(os.getenv("DB_POOL_SIZE", "2")),
    max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "3")),
    pool_timeout=30,
    pool_recycle=300,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    """FastAPI dependency that yields a DB session and closes it afterward."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
