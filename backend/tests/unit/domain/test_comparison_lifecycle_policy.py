"""
Unit tests for ComparisonLifecyclePolicy, execution lock registry, and SQLSTATE 55P03 detection.
"""
import uuid
import pytest
from sqlalchemy.exc import OperationalError

from src.domain.enums.comparison_status_enum import ComparisonStatusEnum
from src.domain.exceptions.revalidation_exceptions import (
    ComparisonProcessingLockedError,
    HistoricalComparisonLockedError,
)
from src.domain.services.comparison_lifecycle_policy import (
    ComparisonExecutionLockRegistry,
    ComparisonLifecyclePolicy,
    is_db_lock_not_available_error,
    normalize_lifecycle_status,
)


@pytest.mark.parametrize(
    "status_val",
    [ComparisonStatusEnum.BORRADOR, "BORRADOR", ComparisonStatusEnum.ERROR, "ERROR"],
)
def test_policy_allows_borrador_and_error_for_all_mutable_operations(status_val):
    cid = uuid.uuid4()
    expected = normalize_lifecycle_status(status_val)
    assert ComparisonLifecyclePolicy.assert_can_calculate(cid, status_val) == expected
    assert ComparisonLifecyclePolicy.assert_can_mutate_files(cid, status_val) == expected
    assert ComparisonLifecyclePolicy.assert_can_delete_or_detach_file(cid, status_val) == expected
    assert ComparisonLifecyclePolicy.assert_can_attach_evidence(cid, status_val) == expected
    assert ComparisonLifecyclePolicy.assert_can_delete(cid, status_val) == expected
    assert ComparisonLifecyclePolicy.assert_can_update(cid, status_val) == expected


@pytest.mark.parametrize(
    "assertion_fn",
    [
        ComparisonLifecyclePolicy.assert_can_calculate,
        ComparisonLifecyclePolicy.assert_can_mutate_files,
        ComparisonLifecyclePolicy.assert_can_delete_or_detach_file,
        ComparisonLifecyclePolicy.assert_can_attach_evidence,
        ComparisonLifecyclePolicy.assert_can_delete,
        ComparisonLifecyclePolicy.assert_can_update,
    ],
)
def test_policy_blocks_completada_across_every_mutation_operation(assertion_fn):
    cid = uuid.uuid4()
    with pytest.raises(HistoricalComparisonLockedError) as exc_info:
        assertion_fn(cid, ComparisonStatusEnum.COMPLETADA)
    assert exc_info.value.error_code == "HISTORICAL_COMPARISON_LOCKED"
    assert exc_info.value.comparison_id == str(cid)
    assert exc_info.value.current_status == "COMPLETADA"


@pytest.mark.parametrize(
    "assertion_fn",
    [
        ComparisonLifecyclePolicy.assert_can_calculate,
        ComparisonLifecyclePolicy.assert_can_mutate_files,
        ComparisonLifecyclePolicy.assert_can_delete_or_detach_file,
        ComparisonLifecyclePolicy.assert_can_attach_evidence,
        ComparisonLifecyclePolicy.assert_can_delete,
        ComparisonLifecyclePolicy.assert_can_update,
    ],
)
def test_policy_blocks_procesando_and_unknown_status_across_every_mutation_operation(assertion_fn):
    cid = uuid.uuid4()
    for blocked in (ComparisonStatusEnum.PROCESANDO, "PROCESANDO", "UNEXPECTED"):
        with pytest.raises(ComparisonProcessingLockedError) as exc_info:
            assertion_fn(cid, blocked)
        assert exc_info.value.error_code == "COMPARISON_PROCESSING_LOCKED"
        assert exc_info.value.comparison_id == str(cid)


def test_execution_lock_registry_mutual_exclusion_and_exception_cleanup():
    registry = ComparisonExecutionLockRegistry()
    cid = uuid.uuid4()

    with pytest.raises(RuntimeError, match="boom"):
        with registry.acquire(cid, operation="soft_delete"):
            with pytest.raises(ComparisonProcessingLockedError) as exc_info:
                with registry.acquire(cid, operation="recalculation"):
                    pass
            assert exc_info.value.error_code == "COMPARISON_PROCESSING_LOCKED"
            raise RuntimeError("boom")

    # Lock must be cleanly released after exception so subsequent acquire succeeds
    with registry.acquire(cid, operation="recalculation"):
        pass


def test_is_db_lock_not_available_error_detection():
    class _PgErr(Exception):
        sqlstate = "55P03"

    class _LockNotAvailable(Exception):
        pass

    assert is_db_lock_not_available_error(OperationalError("SELECT ...", {}, _PgErr("busy"))) is True
    assert is_db_lock_not_available_error(_LockNotAvailable("row locked")) is True
    assert is_db_lock_not_available_error(RuntimeError("could not obtain lock on relation")) is True
    assert is_db_lock_not_available_error(RuntimeError("unrelated error")) is False
