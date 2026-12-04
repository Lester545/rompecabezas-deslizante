"""Fábricas compartidas por las pruebas del juego. El tiempo y la aleatoriedad siempre son explícitos."""

import random
from datetime import datetime, timedelta, timezone

from django.contrib.auth import get_user_model

from game.models import Game, Level
from game.score import compute_points

T0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


def at(seconds):
    """El instante ``seconds`` posterior a T0 (se admiten fracciones)."""
    return T0 + timedelta(seconds=seconds)


def seeded_rng(seed=7):
    return random.Random(seed)


def make_user(name="ana"):
    return get_user_model().objects.create_user(name, f"{name}@example.com", "x")


def almost_solved(size):
    """Un tablero a un movimiento válido de resolverse: el hueco está junto a la última ficha."""
    cells = list(range(1, size * size))
    cells.insert(-1, 0)
    return cells


def winning_tile(size):
    return size * size - 1


def make_game(user, slug="facil", *, board=None, moves_used=0, started_at=T0, **fields):
    """Inserta una Game con tablero, número de movimientos y hora de inicio explícitos.

    El límite de tiempo vale por omisión ``started_at`` más el límite del nivel.
    """
    level = Level.objects.get(slug=slug)
    board = list(almost_solved(level.size) if board is None else board)
    values = {
        "status": Game.ACTIVE,
        "initial_board": board,
        "board": board,
        "moves_used": moves_used,
        "started_at": started_at,
        "deadline": started_at + timedelta(seconds=level.time_limit_seconds),
    }
    values.update(fields)
    return Game.objects.create(user=user, level=level, **values)


def make_won(user, slug="facil", *, started_at=T0, seconds=60, moves_used=30):
    level = Level.objects.get(slug=slug)
    remaining = level.time_limit_seconds - seconds
    return make_game(
        user,
        slug,
        started_at=started_at,
        moves_used=moves_used,
        status=Game.WON,
        ended_at=started_at + timedelta(seconds=seconds),
        seconds_remaining=remaining,
        moves_remaining=level.move_limit - moves_used,
        score=compute_points(remaining, moves_used, level.multiplier),
    )


def make_lost(user, slug="facil", reason=Game.TIMEOUT, *, started_at=T0, seconds=60):
    return make_game(
        user,
        slug,
        started_at=started_at,
        status=Game.LOST,
        loss_reason=reason,
        ended_at=started_at + timedelta(seconds=seconds),
    )


def make_user_who_won(slugs, name="ana"):
    """Un usuario con una partida ganada por cada slug y ninguna partida activa."""
    user = make_user(name)
    for slug in slugs:
        make_won(user, slug)
    return user


def make_completed_user(name="ana"):
    return make_user_who_won(["facil", "normal", "dificil"], name)
