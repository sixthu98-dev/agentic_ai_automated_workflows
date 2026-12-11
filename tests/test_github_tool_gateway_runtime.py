"""Integration tests for the real IPL -> Gateway -> adapter execution path.

All adapters are deterministic in-memory fakes. These tests make no network
calls and use no real credential material.
"""
from __future__ import annotations

from dataclasses import replace

import pytest

from gateway_missing import unused  # type: ignore[import-not-found]
