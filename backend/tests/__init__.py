"""Test suite package initialization and pytest compatibility shim.

If pytest is installed, it is used directly. If not installed, this provides
a lightweight shim for `approx`, `raises`, and `fixture` so tests can run
under standard `python -m unittest` without requiring external dependencies.
"""

import math
import sys
import types

if "pytest" not in sys.modules:
    try:
        import pytest  # noqa: F401
    except ImportError:
        shim = types.ModuleType("pytest")

        class _Approx:
            def __init__(self, expected, rel=1e-4, abs_tol=1e-4):
                self.expected = expected
                self.rel = rel
                self.abs_tol = abs_tol

            def __eq__(self, actual):
                try:
                    return math.isclose(float(actual), float(self.expected), rel_tol=self.rel, abs_tol=self.abs_tol)
                except Exception:
                    return actual == self.expected

            def __repr__(self):
                return f"approx({self.expected})"

        class _RaisesContext:
            def __init__(self, exc_type):
                self.exc_type = exc_type
                self.value = None

            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_val, exc_tb):
                if exc_type is None:
                    raise AssertionError(f"Expected exception {self.exc_type.__name__} was not raised")
                if not issubclass(exc_type, self.exc_type):
                    return False
                self.value = exc_val
                return True

        shim.approx = lambda expected, rel=1e-4, abs_tol=1e-4: _Approx(expected, rel, abs_tol)
        shim.raises = lambda exc_type: _RaisesContext(exc_type)
        shim.fixture = lambda func: func

        sys.modules["pytest"] = shim
