"""Ciclo de vida de las partidas.

Cada función pública corre en una transacción, bloquea primero la fila del usuario
(un mutex por usuario) y después la de la partida. El navegador propone; el servidor
decide el tiempo, la legalidad de cada movimiento y el puntaje.
"""

import math
import random
from dataclasses import dataclass
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from game import engine
from game.models import Game, Level, Move
from game.score import compute_points

FINAL_ORDER = 3


class LevelLocked(Exception):
    """Se conserva por compatibilidad; los tres niveles están siempre disponibles."""


class ConfirmRequired(Exception):
    """Hay una partida activa en otro nivel y hace falta confirmar el abandono."""


class Stale(Exception):
    """La partida terminó o el número de movimiento no es el esperado."""


@dataclass(frozen=True)
class LevelEntry:
    level: Level
    playable: bool
    passed: bool
    current: bool
    active_game: Game | None


@dataclass(frozen=True)
class Catalog:
    levels: list
    completed: bool
    current_level: Level | None
    active_game: Game | None


@dataclass(frozen=True)
class Outcome:
    """Estado que se devuelve al cliente tras una consulta o una acción."""

    game: Game
    move: Move | None = None
    tile_in_place: bool = False
    ended: Game | None = None
    next_level: Level | None = None
    completed_all: bool = False
    can_switch: bool = True


def won_orders(user):
    """Órdenes de los niveles que el usuario ha ganado."""
    return set(Game.objects.filter(user=user, status=Game.WON).values_list("level__order", flat=True))


def completed(user):
    return FINAL_ORDER in won_orders(user)


def current_order(user):
    won = won_orders(user)
    return None if FINAL_ORDER in won else max(won, default=0) + 1


def playable(user, level):
    """Los tres niveles son jugables desde el inicio; no hay desbloqueo."""
    return True


def _current_order(won):
    return None if FINAL_ORDER in won else max(won, default=0) + 1


def _is_playable(order, won):
    return True


@transaction.atomic
def levels_for(user, now=None):
    """Catálogo de niveles; una partida vencida se cierra pero nunca se reinicia."""
    now = now or timezone.now()
    _lock_user(user)
    active = _active_game(user)
    if active is not None and _expire(active, now):
        active = None
    won = won_orders(user)
    current = _current_order(won)
    entries = [
        LevelEntry(
            level=level,
            playable=True,
            passed=level.order in won,
            current=level.order == current,
            active_game=active if active is not None and active.level_id == level.id else None,
        )
        for level in Level.objects.all()
    ]
    return Catalog(
        levels=entries,
        completed=FINAL_ORDER in won,
        current_level=next((entry.level for entry in entries if entry.current), None),
        active_game=active,
    )


@transaction.atomic
def finalize_expired(user, now=None):
    """Cierra como TIEMPO_AGOTADO la partida activa vencida, si la hay."""
    now = now or timezone.now()
    _lock_user(user)
    active = _active_game(user)
    if active is not None and _expire(active, now):
        return active
    return None


@transaction.atomic
def start(user, level, confirm=False, now=None, rng=None):
    """Inicia ``level``. Si hay otra partida activa, exige confirmación."""
    now = now or timezone.now()
    _lock_user(user)
    active = _active_game(user)
    if active is not None and _expire(active, now):
        active = None
    if active is not None:
        if active.level_id == level.id:
            return active
        if not confirm:
            raise ConfirmRequired(level.slug)
        _finish(active, Game.LOST, Game.ABANDONED, now)
    return _create_game(user, level, now, rng)


@transaction.atomic
def state(user, game_id, now=None, rng=None):
    """Estado de una partida del usuario. La vencida se cierra y se muestra terminada."""
    now = now or timezone.now()
    _lock_user(user)
    game = _get_game(user, game_id)
    if _expire(game, now):
        return Outcome(game=game, ended=game)
    return Outcome(game=game)


@transaction.atomic
def move(user, game_id, tile, seq, now=None, rng=None):
    """Aplica un movimiento. Devuelve Stale si la partida ya terminó o el seq es incorrecto."""
    now = now or timezone.now()
    _lock_user(user)
    game = _get_game(user, game_id)
    if game.status != Game.ACTIVE:
        raise Stale("the game is finished")
    if _expire(game, now):
        return Outcome(game=game, ended=game)
    if seq != game.moves_used + 1:
        raise Stale("unexpected move number")
    level = game.level
    if not 1 <= tile < level.size * level.size:
        raise ValueError(f"tile {tile!r} is not on the board")

    board = tuple(game.board)
    try:
        new_board = engine.apply_move(board, level.size, tile)
        valid = True
    except engine.InvalidMove:
        new_board, valid = board, False
    game.board = list(new_board)
    game.moves_used += 1
    game.save(update_fields=["board", "moves_used"])
    entry = Move.objects.create(game=game, seq=game.moves_used, tile=tile, valid=valid, created_at=now)
    in_place = valid and engine.tile_in_place(new_board, tile)

    if valid and engine.is_solved(new_board):
        return _won(game, entry, in_place, now)
    if game.moves_used >= level.move_limit:
        _finish(game, Game.LOST, Game.MOVE_LIMIT, now)
        return Outcome(game=game, move=entry, tile_in_place=in_place, ended=game)
    return Outcome(game=game, move=entry, tile_in_place=in_place)


@transaction.atomic
def abandon(user, game_id, now=None):
    """Abandona una partida activa; una partida ya terminada responde Stale."""
    now = now or timezone.now()
    _lock_user(user)
    game = _get_game(user, game_id)
    if game.status != Game.ACTIVE:
        raise Stale("the game is finished")
    if _expire(game, now):
        return Outcome(game=game, ended=game)
    _finish(game, Game.LOST, Game.ABANDONED, now)
    return Outcome(game=game, ended=game)


def remaining_seconds(game, now=None):
    """Segundos enteros restantes según el reloj del servidor."""
    now = now or timezone.now()
    return max(0, math.floor((game.deadline - now).total_seconds()))


def _won(game, entry, in_place, now):
    level = game.level
    game.status = Game.WON
    game.ended_at = now
    game.seconds_remaining = remaining_seconds(game, now)
    game.moves_remaining = level.move_limit - game.moves_used
    game.score = compute_points(game.seconds_remaining, game.moves_used, level.multiplier)
    game.save(update_fields=["status", "ended_at", "seconds_remaining", "moves_remaining", "score"])
    next_level = None
    if level.order < FINAL_ORDER:
        next_level = Level.objects.get(order=level.order + 1)
    return Outcome(
        game=game,
        move=entry,
        tile_in_place=in_place,
        next_level=next_level,
        completed_all=level.order == FINAL_ORDER,
    )


def _get_game(user, game_id):
    games = Game.objects.select_for_update(of=("self",)).select_related("level")
    return games.get(user=user, pk=game_id)


def _lock_user(user):
    get_user_model().objects.select_for_update().get(pk=user.pk)


def _active_game(user):
    games = Game.objects.select_for_update(of=("self",)).select_related("level")
    return games.filter(user=user, status=Game.ACTIVE).first()


def _expire(game, now):
    """Cierra la partida por tiempo si ya pasó el límite; el fin es el límite."""
    if game.status != Game.ACTIVE or now < game.deadline:
        return False
    _finish(game, Game.LOST, Game.TIMEOUT, game.deadline)
    return True


def _finish(game, status, loss_reason, ended_at):
    game.status = status
    game.loss_reason = loss_reason
    game.ended_at = ended_at
    game.save(update_fields=["status", "loss_reason", "ended_at"])


def _create_game(user, level, now, rng):
    board = list(engine.shuffle(level.size, rng or random.Random()))
    return Game.objects.create(
        user=user,
        level=level,
        initial_board=board,
        board=board,
        started_at=now,
        deadline=now + timedelta(seconds=level.time_limit_seconds),
    )
