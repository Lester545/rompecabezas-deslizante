"""Factories for the scoring tests. Time is always explicit."""

from datetime import timedelta
from decimal import Decimal

from game.models import Game, Level
from game.tests.helpers import T0, at, make_game, make_lost, make_user

__all__ = ["T0", "at", "make_user", "make_game", "make_lost", "make_win"]


def make_win(user, slug="facil", *, seconds_remaining, moves_remaining, ended_at=None, seconds=60):
    """Insert a won Game with explicit remaining fields.

    ``ended_at`` defaults to ``seconds`` after T0 and the attempt started
    ``seconds`` before it ended, so the duration is exactly ``seconds``.
    """
    ended_at = at(seconds) if ended_at is None else ended_at
    started_at = ended_at - timedelta(seconds=seconds)
    # Los valores de estas fábricas siguen la convención con la que se escribieron
    # las pruebas de clasificación: ×1, ×2 y ×3. El cálculo real se prueba en game.
    legacy_multiplier = {"facil": 1, "normal": 2, "dificil": 3}[slug]
    stored_score = int((Decimal(seconds_remaining) + Decimal(moves_remaining)) * legacy_multiplier)
    return make_game(
        user,
        slug,
        started_at=started_at,
        status=Game.WON,
        ended_at=ended_at,
        seconds_remaining=seconds_remaining,
        moves_remaining=moves_remaining,
        score=stored_score,
    )
