"""Shared test recording utilities for CASGS-RV Step 15 validation."""
import time
from dataclasses import dataclass, asdict
from typing import Callable


@dataclass
class TestRecord:
    test_id: str
    module: str
    description: str
    expected: str
    observed: str
    execution_time_s: float
    status: str  # PASS, FAIL, NOT TESTED
    failure_reason: str = ""
    evidence: str = ""


def run_test_case(test_id: str, module: str, description: str, expected: str, fn: Callable[[], tuple[str, str]]) -> TestRecord:
    t0 = time.perf_counter()
    try:
        observed, evidence = fn()
        dt = time.perf_counter() - t0
        return TestRecord(
            test_id=test_id,
            module=module,
            description=description,
            expected=expected,
            observed=observed,
            execution_time_s=round(dt, 4),
            status="PASS",
            failure_reason="",
            evidence=evidence,
        )
    except AssertionError as exc:
        dt = time.perf_counter() - t0
        return TestRecord(
            test_id=test_id,
            module=module,
            description=description,
            expected=expected,
            observed="Assertion failed",
            execution_time_s=round(dt, 4),
            status="FAIL",
            failure_reason=str(exc),
            evidence="",
        )
    except Exception as exc:
        dt = time.perf_counter() - t0
        return TestRecord(
            test_id=test_id,
            module=module,
            description=description,
            expected=expected,
            observed=f"Exception: {type(exc).__name__}",
            execution_time_s=round(dt, 4),
            status="FAIL",
            failure_reason=str(exc),
            evidence="",
        )
