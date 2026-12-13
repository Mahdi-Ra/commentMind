from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool
from app.core.config import settings


engine = create_async_engine(
    settings.ASYNC_DATABASE_URL,
    echo=settings.DEBUG,
    # Celery invokes each async task through asyncio.run(), creating a new
    # event loop. asyncpg connections are bound to the loop that created them;
    # a reusable pool can therefore hand a connection to a different loop.
    # NullPool keeps the API and worker safe by opening and closing each
    # connection in the active loop. The deployment is intentionally small,
    # and correctness is more important than connection reuse here.
    poolclass=NullPool,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
