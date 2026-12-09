from datetime import date
from pathlib import Path

import pytest

FIX = Path(__file__).parent / "fixtures"
BUGUN = date(2026, 12, 9)


@pytest.fixture
def oku():
    def _oku(ad: str) -> str:
        return (FIX / ad).read_text(encoding="utf-8")
    return _oku
