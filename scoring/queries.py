"""Consultas de solo lectura y ayudas de presentación para las páginas de puntuación.

``scoring`` se apoya en ``game`` (la regla de puntuación está en ``game.score``); ``game``
nunca importa este módulo.
"""

from dataclasses import dataclass
from datetime import timedelta

from django.db.models import Count, F, Max, Q, Sum, Window
from django.db.models.functions import RowNumber

from game.models import Game, Level
from game.score import POINTS, won_with_points

_MICROSECOND = timedelta(microseconds=1)


def win_percent(won, played):
    """Ganadas sobre jugadas como porcentaje entero, mitades redondeadas al alza. None si no hubo jugadas."""
    if not played:
        return None
    return (200 * won + played) // (2 * played)


def average_seconds(total, played):
    """Media de ``total`` (un timedelta) sobre ``played`` intentos, en segundos enteros.

    Trabaja con microsegundos enteros mediante aritmética entera y redondea las mitades al alza.
    ``round()`` de Python redondearía las mitades al par (100,5 s daría 100).
    """
    if not played:
        return None
    microseconds = total // _MICROSECOND
    return (2 * microseconds + played * 1_000_000) // (2 * played * 1_000_000)


def format_clock(seconds):
    """``mm:ss`` con minutos que nunca se agrupan en horas."""
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


@dataclass(frozen=True)
class LevelStats:
    """Una fila de la tabla del perfil. El formato de presentación se deja a la vista."""

    name: str
    slug: str
    played: int
    won: int
    lost: int
    win_percent: int | None
    best: int | None
    average_seconds: int | None


@dataclass(frozen=True)
class PlayerStats:
    levels: list  # un LevelStats por nivel, en Level.order
    totals: LevelStats


def _stats_row(name, slug, played, won, total, best):
    return LevelStats(
        name=name,
        slug=slug,
        played=played,
        won=won,
        lost=played - won,
        win_percent=win_percent(won, played),
        best=best,
        average_seconds=average_seconds(total, played),
    )


def player_stats(user):
    """Estadísticas propias del usuario: una fila por nivel más una fila de totales.

    Dos consultas, sea cual sea el número de intentos: los niveles y un agregado
    agrupado sobre los intentos terminados. Los intentos activos no se cuentan y
    aquí no se finaliza nada (la vista lo hace antes de llamar a esta función).
    El ``best`` de los totales es la SUMA de los mejores por nivel, una cifra solo
    de presentación que nunca alimenta una consulta de clasificación; es None si
    ningún nivel tiene una victoria.
    """
    levels = list(Level.objects.all())
    grouped = {
        row["level_id"]: row
        for row in Game.objects.filter(user=user)
        .exclude(status=Game.ACTIVE)
        .order_by()
        .values("level_id")
        .annotate(
            played=Count("pk"),
            won=Count("pk", filter=Q(status=Game.WON)),
            total=Sum(F("ended_at") - F("started_at")),
            best=Max(POINTS, filter=Q(status=Game.WON)),
        )
    }

    rows = []
    for level in levels:
        row = grouped.get(level.pk)
        if row is None:
            rows.append(_stats_row(level.name, level.slug, 0, 0, timedelta(0), None))
        else:
            rows.append(_stats_row(level.name, level.slug, row["played"], row["won"], row["total"], row["best"]))

    bests = [row.best for row in rows if row.best is not None]
    totals = _stats_row(
        "Totales",
        "",
        sum(row.played for row in rows),
        sum(row.won for row in rows),
        sum((row["total"] for row in grouped.values()), timedelta(0)),
        sum(bests) if bests else None,
    )
    return PlayerStats(levels=rows, totals=totals)


def best_attempts():
    """Un intento ganado por (nivel, usuario): el de más puntos y, después, el de finalización más temprana.

    PostgreSQL ``DISTINCT ON``. El intento conservado es el que clasifica la
    tabla de posiciones, por lo que su ``ended_at`` desempata frente a otros usuarios.
    """
    return (
        won_with_points()
        .order_by("level_id", "user_id", "-points", "ended_at", "pk")
        .distinct("level_id", "user_id")
    )


def top_ten():
    """Los diez primeros mejores intentos clasificados de cada nivel, como diccionarios.

    Solo se clasifican los mejores intentos (``pk__in`` filtra antes de la ventana) y
    la posición se reinicia en cada nivel. El orden es total y estricto: puntos
    descendentes, después la finalización más temprana del mejor intento y, por último,
    el nombre de usuario (único), de modo que dos filas nunca comparten posición.
    """
    return (
        Game.objects.filter(pk__in=best_attempts().values("pk"))
        .annotate(
            points=POINTS,
            position=Window(
                RowNumber(),
                partition_by=F("level_id"),
                order_by=[F("points").desc(), F("ended_at").asc(), F("user__username").asc()],
            ),
        )
        .filter(position__lte=10)
        .order_by("level_id", "position")
        .values("level_id", "user_id", "user__username", "points", "position")
    )


def viewer_bests(user):
    """Mejor intento propio del visitante en cada nivel que ha ganado, con ``points``.

    Filtrar por usuario antes de ``DISTINCT ON`` es seguro aquí porque el usuario
    forma parte de la partición.
    """
    return best_attempts().filter(user=user)


def position_of(user, level, best):
    """Posición estricta del visitante en ``level``: 1 más los usuarios que superan ``best``.

    ``best`` es el mejor intento del visitante en ese nivel (de ``viewer_bests``).
    Un usuario lo supera exactamente cuando lo hace su propio mejor intento, porque el
    orden compara los intentos de un usuario léxicamente, de modo que no hace falta
    una subconsulta de mejor intento. Esto es un conteo a propósito: filtrar por usuario
    el queryset ya ordenado ``top_ten`` situaría al visitante antes de contar a los
    demás usuarios y siempre devolvería la posición 1.
    """
    beaten_by = (
        Q(points__gt=best.points)
        | Q(points=best.points, ended_at__lt=best.ended_at)
        | Q(points=best.points, ended_at=best.ended_at, user__username__lt=user.username)
    )
    others = won_with_points().filter(level=level).exclude(user=user).filter(beaten_by)
    return 1 + others.order_by().values("user").distinct().count()


@dataclass(frozen=True)
class OwnPosition:
    """Puesto del visitante en un nivel donde no aparece en las filas visibles."""

    position: int
    points: int


@dataclass(frozen=True)
class LevelBoard:
    """Una tabla de clasificación.

    ``rows`` son los diccionarios ``top_ten`` del nivel más ``is_viewer``;
    ``own`` es None cuando el visitante no ha ganado en el nivel o ya está en ``rows``.
    """

    level: Level
    rows: list
    own: OwnPosition | None


def leaderboard(user):
    """Un ``LevelBoard`` por nivel, en ``Level.order``.

    Tres consultas (niveles, los diez primeros y los mejores del visitante) sea
    cual sea el número de jugadores, más un conteo por cada nivel en el que el
    visitante tiene una victoria pero está fuera de los diez primeros.
    """
    levels = list(Level.objects.all())
    rows_by_level = {level.pk: [] for level in levels}
    for row in top_ten():
        rows_by_level[row["level_id"]].append({**row, "is_viewer": row["user_id"] == user.pk})
    bests = {game.level_id: game for game in viewer_bests(user)}

    boards = []
    for level in levels:
        rows = rows_by_level[level.pk]
        best = bests.get(level.pk)
        own = None
        if best is not None and not any(row["is_viewer"] for row in rows):
            own = OwnPosition(position_of(user, level, best), best.points)
        boards.append(LevelBoard(level=level, rows=rows, own=own))
    return boards
