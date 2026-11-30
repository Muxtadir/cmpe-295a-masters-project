"""Standalone test runner that executes all test functions across the test suite."""

import inspect
import sys
import time
from pathlib import Path

# Ensure app package is importable
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

# Ensure tests package (and pytest shim if needed) is imported
import tests  # noqa: F401

from tests import (
    test_market_basket,
    test_inventory_agent_logic,
    test_evaluation_metrics_math,
    test_association_backtest_no_leakage,
    test_auth_and_roles,
)

MODULES = [
    ("Market Basket Analysis", test_market_basket),
    ("Inventory Agent Logic", test_inventory_agent_logic),
    ("Evaluation Metrics Math", test_evaluation_metrics_math),
    ("Association Backtest No-Leakage", test_association_backtest_no_leakage),
    ("Auth & Roles RBAC", test_auth_and_roles),
]


def run_all():
    total_passed = 0
    total_failed = 0
    total_errors = []

    start_time = time.time()
    print("==================================================")
    print(" Running CMPE 295A Backend Test Suite")
    print("==================================================")

    for mod_name, mod in MODULES:
        print(f"\n--- {mod_name} ({mod.__name__}) ---")
        # Find all functions starting with test_
        test_funcs = [
            (name, func)
            for name, func in inspect.getmembers(mod, inspect.isfunction)
            if name.startswith("test_")
        ]

        # Check if module has db_session fixture
        db_fixture = getattr(mod, "db_session", None)

        for name, func in test_funcs:
            sig = inspect.signature(func)
            try:
                if "db_session" in sig.parameters and db_fixture is not None:
                    # Provide generator fixture
                    gen = db_fixture()
                    val = next(gen)
                    try:
                        func(val)
                    finally:
                        try:
                            next(gen)
                        except StopIteration:
                            pass
                else:
                    func()
                print(f"  [PASS] {name}")
                total_passed += 1
            except Exception as e:
                print(f"  [FAIL] {name}: {e}")
                total_failed += 1
                total_errors.append((mod_name, name, e))

    elapsed = time.time() - start_time
    print("\n==================================================")
    print(f"Summary: {total_passed} passed, {total_failed} failed in {elapsed:.2f}s")
    print("==================================================")

    if total_failed > 0:
        print("\nFailures:")
        for mod, name, err in total_errors:
            print(f"  - [{mod}] {name}: {err}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(run_all())
