"""Regla de puntaje, calculada y guardada en el servidor.

La fórmula de la ficha es (1500 + 2 * segundos_restantes - 1 * movimientos) * multiplicador,
con un mínimo de 100 * multiplicador cuando la partida se gana. El resultado se guarda
en Game.score en el movimiento ganador; las vistas solo lo leen.
"""

from decimal import Decimal, ROUND_HALF_UP

from django.db.models import F

from .models import Game

POINTS = F("score")


def compute_points(seconds_remaining, moves_used, multiplier):
    """Puntaje entero de una partida ganada."""
    base = max(100, 1500 + 2 * seconds_remaining - moves_used)
    value = Decimal(base) * Decimal(multiplier)
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def won_with_points():
    """Partidas ganadas, cada una con ``points`` igual a su puntaje guardado."""
    return Game.objects.filter(status=Game.WON).annotate(points=POINTS)


def score_breakdown(game):
    """Desglose que muestra el panel final, o None si la partida no se ganó."""
    if game.status != Game.WON or game.score is None:
        return None
    return {
        "seconds_remaining": game.seconds_remaining,
        "moves_remaining": game.moves_remaining,
        "multiplier": game.level.multiplier,
        "points": game.score,
    }
