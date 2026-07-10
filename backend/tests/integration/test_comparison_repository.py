import pytest
from datetime import date, datetime, timezone
import uuid
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from src.infrastructure.database.base import Base
from src.infrastructure.repositories.comparison_repository_impl import ComparisonRepositoryImpl
from src.domain.entities.comparison import Comparison
from src.domain.enums.provider_enum import ProviderEnum
from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.infrastructure.database.models.comparison_model import ComparisonModel

# Import other models so they are registered on Base.metadata
from src.infrastructure.database.models.uploaded_file_model import UploadedFileModel
from src.infrastructure.database.models.comparison_log_model import ComparisonLogModel

@pytest.mark.asyncio
async def test_soft_delete_and_list_active():
    # 1. Initialize async SQLite engine
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=True)
    
    # 2. Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        
    # 3. Create session maker
    AsyncSessionLocal = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    
    async with AsyncSessionLocal() as session:
        repo = ComparisonRepositoryImpl(session)
        
        # 4. Insert a comparison
        comparison = Comparison(
            id=uuid.uuid4(),
            name="Test Comparison",
            provider=ProviderEnum.CLARO_FIJO,
            month_previous=date(2026, 5, 1),
            month_current=date(2026, 6, 1),
            status=ComparisonStatusEnum.BORRADOR,
            version=1,
            is_deleted=False,
            deleted_at=None,
            completed_at=None,
            execution_time_seconds=None,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        
        created = await repo.create(comparison)
        assert created.id == comparison.id
        
        # Verify it is listed as active
        items, total = await repo.list_active(skip=0, limit=20)
        assert total == 1
        assert len(items) == 1
        assert items[0].id == comparison.id
        assert items[0].is_deleted is False
        
        # 5. Perform soft delete
        deleted = await repo.soft_delete(comparison.id)
        assert deleted is True
        
        # 6. List active again
        items_after, total_after = await repo.list_active(skip=0, limit=20)
        
        print("TOTAL AFTER DELETE:", total_after)
        print("ITEMS AFTER DELETE:", items_after)
        if items_after:
            print("IS DELETED FOR FIRST ITEM:", items_after[0].is_deleted)
            
        assert total_after == 0, f"Expected total to be 0, got {total_after}"
        assert len(items_after) == 0, f"Expected 0 items, got {len(items_after)}"
        
    await engine.dispose()
