import pytest
import uuid
from datetime import date, datetime, timezone
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from src.infrastructure.database.base import Base
from src.domain.entities.annual_tariff_config import AnnualTariffConfig
from src.domain.enums.provider_enum import ProviderEnum
from src.infrastructure.repositories.annual_tariff_config_repository_impl import AnnualTariffConfigRepositoryImpl
from src.infrastructure.database.models.annual_tariff_config_model import AnnualTariffConfigModel

@pytest.mark.asyncio
async def test_annual_tariff_config_crud():
    # 1. Initialize SQLite engine
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=True)
    
    # 2. Create tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        
    # 3. Create session
    AsyncSessionLocal = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autocommit=False,
        autoflush=False,
    )
    
    async with AsyncSessionLocal() as session:
        repo = AnnualTariffConfigRepositoryImpl(session)
        
        # Create a new config
        config = AnnualTariffConfig(
            id=uuid.uuid4(),
            provider=ProviderEnum.CW,
            year=2026,
            annual_adjustment_rate=0.1015,
            effective_from=date(2026, 1, 1),
            description="IPC Colombia 2026",
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc)
        )
        
        created = await repo.create(config)
        assert created.id == config.id
        assert created.provider == ProviderEnum.CW
        assert created.year == 2026
        assert created.annual_adjustment_rate == 0.1015
        
        # Read it back by provider and year
        fetched = await repo.get_by_provider_and_year(ProviderEnum.CW, 2026)
        assert fetched is not None
        assert fetched.id == config.id
        
        # Update
        config.annual_adjustment_rate = 0.05
        config.description = "IPC Ajustado 5%"
        updated = await repo.update(config)
        assert updated.annual_adjustment_rate == 0.05
        assert updated.description == "IPC Ajustado 5%"
        
        # Delete
        success = await repo.delete(config.id)
        assert success is True
        
        # Verify deleted
        fetched_deleted = await repo.get_by_id(config.id)
        assert fetched_deleted is None
