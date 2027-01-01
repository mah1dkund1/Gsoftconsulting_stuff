from pathlib import Path

import pytest

from game.case_loader import load_case
from game.engine import Game

CASE_PATH = Path(__file__).parent.parent / "cases" / "andheri_haveli.json"


@pytest.fixture
def game() -> Game:
    return Game(load_case(CASE_PATH))
