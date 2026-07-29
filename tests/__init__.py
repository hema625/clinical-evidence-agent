"""Test package.

Present so `tests` imports as a package and shared helpers (e.g. the network guard's
exception type in `conftest.py`) resolve to one module identity — without it, pytest and
a test module can import the same conftest twice under different names, and `except`
clauses stop matching.
"""
