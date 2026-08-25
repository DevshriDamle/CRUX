"""
CRUX — Database initialisation: extensions, tables, indexes and seed lookups.
"""
import logging

from sqlalchemy import select, text

from app.core.config import settings
from app.db.base import AsyncSessionFactory, Base, engine
from app.models import *  # noqa: F401,F403 - registers every model on Base.metadata

logger = logging.getLogger(__name__)

# Approximate-nearest-neighbour indexes for the matching engine. HNSW gives
# much better recall/latency than IVFFlat at our scale and needs no training.
VECTOR_INDEXES = (
    """
    CREATE INDEX IF NOT EXISTS ix_user_embeddings_hnsw
    ON user_embeddings USING hnsw (embedding vector_cosine_ops)
    """,
    """
    CREATE INDEX IF NOT EXISTS ix_problem_embeddings_hnsw
    ON problem_embeddings USING hnsw (embedding vector_cosine_ops)
    """,
)

# Trigram indexes powering the marketplace's fuzzy search.
TEXT_INDEXES = (
    "CREATE INDEX IF NOT EXISTS ix_problems_title_trgm ON problems USING gin (title gin_trgm_ops)",
    "CREATE INDEX IF NOT EXISTS ix_users_fullname_trgm ON users USING gin (full_name gin_trgm_ops)",
    "CREATE INDEX IF NOT EXISTS ix_users_username_trgm ON users USING gin (username gin_trgm_ops)",
)

_pgvector_available = False


def pgvector_available() -> bool:
    """Whether the `vector` extension loaded - the matcher degrades without it."""
    return _pgvector_available


async def init_db() -> None:
    """Create extensions and tables, then load canonical lookup rows."""
    global _pgvector_available

    async with engine.begin() as conn:
        for extension in ("vector", "pg_trgm", "uuid-ossp"):
            try:
                await conn.execute(text(f'CREATE EXTENSION IF NOT EXISTS "{extension}"'))
                if extension == "vector":
                    _pgvector_available = True
            except Exception as exc:
                logger.warning("Could not create extension %s: %s", extension, exc)

    if not _pgvector_available:
        # Confirm it isn't already installed by a superuser-run migration.
        async with engine.connect() as conn:
            result = await conn.execute(
                text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
            )
            _pgvector_available = result.scalar() is not None

    if not _pgvector_available:
        logger.error(
            "pgvector is NOT installed. Embedding tables cannot be created and AI "
            "matching will fall back to attribute-overlap scoring."
        )

    if settings.AUTO_CREATE_TABLES:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database tables created / verified.")

        async with engine.begin() as conn:
            statements = TEXT_INDEXES + (VECTOR_INDEXES if _pgvector_available else ())
            for statement in statements:
                try:
                    await conn.execute(text(statement))
                except Exception as exc:
                    logger.warning("Index creation skipped (%s): %s", statement.split()[5], exc)

    if settings.SEED_LOOKUPS_ON_STARTUP:
        await seed_lookups()
    await promote_admins()


# -- CANONICAL LOOKUP DATA -------------------------------------
SKILLS = [
    ("Python", "python", "Programming"),
    ("JavaScript", "javascript", "Programming"),
    ("TypeScript", "typescript", "Programming"),
    ("Rust", "rust", "Programming"),
    ("Go", "go", "Programming"),
    ("C / C++", "c-cpp", "Programming"),
    ("Embedded C", "embedded-c", "Hardware"),
    ("Machine Learning", "machine-learning", "AI/ML"),
    ("Deep Learning", "deep-learning", "AI/ML"),
    ("Computer Vision", "computer-vision", "AI/ML"),
    ("NLP", "nlp", "AI/ML"),
    ("Data Science", "data-science", "AI/ML"),
    ("Data Engineering", "data-engineering", "AI/ML"),
    ("React", "react", "Frontend"),
    ("Next.js", "nextjs", "Frontend"),
    ("UI/UX Design", "ui-ux-design", "Design"),
    ("Product Design", "product-design", "Design"),
    ("FastAPI", "fastapi", "Backend"),
    ("Node.js", "nodejs", "Backend"),
    ("Django", "django", "Backend"),
    ("PostgreSQL", "postgresql", "Database"),
    ("MongoDB", "mongodb", "Database"),
    ("Docker", "docker", "DevOps"),
    ("Kubernetes", "kubernetes", "DevOps"),
    ("Cloud (AWS/GCP)", "cloud", "DevOps"),
    ("React Native", "react-native", "Mobile"),
    ("Flutter", "flutter", "Mobile"),
    ("IoT / MQTT", "iot-mqtt", "Hardware"),
    ("Robotics", "robotics", "Hardware"),
    ("Hardware Prototyping", "hardware", "Hardware"),
    ("Mechanical Engineering", "mechanical-eng", "Engineering"),
    ("Electrical Engineering", "electrical-eng", "Engineering"),
    ("Civil Engineering", "civil-eng", "Engineering"),
    ("Chemistry", "chemistry", "Science"),
    ("Biology", "biology", "Science"),
    ("Physics", "physics", "Science"),
    ("Agriculture Science", "agriculture-science", "Science"),
    ("Public Health", "public-health", "Science"),
    ("Finance", "finance", "Business"),
    ("Marketing", "marketing", "Business"),
    ("Operations", "operations", "Business"),
    ("Grant Writing", "grant-writing", "Business"),
    ("Research Methods", "research-methods", "Research"),
    ("Statistics", "statistics", "Research"),
    ("Technical Writing", "technical-writing", "Research"),
    ("Community Organising", "community-organising", "Social"),
    ("Policy", "policy", "Social"),
    ("Education Design", "education-design", "Social"),
]

INTERESTS = [
    ("Agriculture", "agriculture", "\U0001F331"),
    ("Sustainability", "sustainability", "♻️"),
    ("AI / ML", "ai-ml", "\U0001F916"),
    ("Healthcare", "healthcare", "\U0001F3E5"),
    ("IoT", "iot", "\U0001F4E1"),
    ("Education", "education", "\U0001F393"),
    ("Climate Change", "climate", "\U0001F30D"),
    ("Fintech", "fintech", "\U0001F4B0"),
    ("Urban Tech", "urban-tech", "\U0001F3D9️"),
    ("Energy", "energy", "⚡"),
    ("Research", "research", "\U0001F52C"),
    ("Social Impact", "social-impact", "\U0001F499"),
    ("Accessibility", "accessibility", "♿"),
    ("Space", "space", "\U0001F680"),
    ("Water & Sanitation", "water", "\U0001F4A7"),
    ("Mental Health", "mental-health", "\U0001F9E0"),
    ("Open Source", "open-source", "\U0001F419"),
    ("Philosophy & Ethics", "philosophy", "\U0001F4AD"),
]

DOMAINS = [
    ("Agriculture", "agriculture", "\U0001F331", "Food systems, farming, agritech"),
    ("Healthcare", "healthcare", "\U0001F3E5", "Medicine, diagnostics, mental health"),
    ("Education", "education", "\U0001F393", "Learning, EdTech, literacy"),
    ("Climate", "climate", "\U0001F30D", "Environment, sustainability, carbon"),
    ("Energy", "energy", "⚡", "Renewables, storage, efficiency"),
    ("Urban Tech", "urban-tech", "\U0001F3D9️", "Smart cities, transport, housing"),
    ("Fintech", "fintech", "\U0001F4B0", "Finance, payments, inclusion"),
    ("AI & ML", "ai-ml", "\U0001F916", "Models, infrastructure, ethics"),
    ("Water & Sanitation", "water", "\U0001F4A7", "Clean water, sanitation, hygiene"),
    ("Accessibility", "accessibility", "♿", "Assistive tech and inclusive design"),
    ("Open Science", "open-science", "\U0001F52C", "Reproducible research and open data"),
    ("Civic Tech", "civic-tech", "\U0001F3DB️", "Governance, transparency, participation"),
]

BADGES = [
    ("first-problem", "First Problem", "Joined your first problem", "\U0001F331", 5),
    ("problem-poster", "Problem Poster", "Posted your first problem", "\U0001F4DD", 20),
    ("team-player", "Team Player", "Joined 2+ teams", "\U0001F465", 10),
    ("fast-starter", "Fast Starter", "Completed 3 tasks in a week", "⚡", 10),
    ("builder", "Builder", "Published a project to Showcase", "\U0001F3C6", 75),
    ("impact-maker", "Impact Maker", "Project reached 100+ users", "\U0001F30D", 100),
    ("mentor", "Mentor", "Accepted a mentor role on a team", "\U0001F3A4", 30),
    ("streak-30", "Streak", "Active 30 days in a row", "\U0001F525", 20),
    ("innovator", "Innovator", "Reached 2000 reputation points", "\U0001F680", 50),
    ("connector", "Connector", "Connected with 10 collaborators", "\U0001F91D", 15),
    ("showcase-star", "Showcase Star", "Showcase received 50+ views", "⭐", 25),
    ("discussion-starter", "Discussion Starter", "Started 5 problem discussions", "\U0001F4AC", 10),
    ("well-reviewed", "Well Reviewed", "Averaged 4.5+ across 3 peer reviews", "\U0001F31F", 40),
    ("ai-advocate", "AI Advocate", "Applied ML to a real-world problem", "\U0001F916", 15),
]


async def seed_lookups() -> None:
    """Insert canonical skills, interests, domains and badges if missing."""
    from app.models.problem import Domain
    from app.models.user import Badge, Interest, Skill

    async with AsyncSessionFactory() as db:
        existing_skills = set(
            (await db.execute(select(Skill.slug))).scalars().all()
        )
        for name, slug, category in SKILLS:
            if slug not in existing_skills:
                db.add(Skill(name=name, slug=slug, category=category))

        existing_interests = set(
            (await db.execute(select(Interest.slug))).scalars().all()
        )
        for name, slug, icon in INTERESTS:
            if slug not in existing_interests:
                db.add(Interest(name=name, slug=slug, icon=icon))

        existing_domains = set(
            (await db.execute(select(Domain.slug))).scalars().all()
        )
        for name, slug, icon, description in DOMAINS:
            if slug not in existing_domains:
                db.add(Domain(name=name, slug=slug, icon=icon, description=description))

        existing_badges = set(
            (await db.execute(select(Badge.slug))).scalars().all()
        )
        for slug, name, description, icon, points in BADGES:
            if slug not in existing_badges:
                db.add(Badge(slug=slug, name=name, description=description, icon=icon, points=points))

        await db.commit()
        logger.info("Lookup data verified.")


async def promote_admins() -> None:
    """Grant the admin role to every address listed in ADMIN_EMAILS."""
    if not settings.ADMIN_EMAILS:
        return

    from app.models.user import User, UserRole

    async with AsyncSessionFactory() as db:
        result = await db.execute(select(User).where(User.email.in_(settings.ADMIN_EMAILS)))
        for user in result.scalars().all():
            if user.role != UserRole.admin:
                user.role = UserRole.admin
                logger.info("Promoted %s to admin", user.email)
        await db.commit()
