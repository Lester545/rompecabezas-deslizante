from django.core.paginator import Paginator
from django.shortcuts import render
from django.views.decorators.http import require_GET

from game import services
from game.models import Game

from . import queries
from .queries import format_clock, player_stats

DASH = "—"


def _display_row(stats, *, is_total=False):
    """Una fila de la tabla como cadenas. Los recuentos muestran 0 y el resto una raya cuando están vacíos."""
    return {
        "name": stats.name,
        "is_total": is_total,
        "played": stats.played,
        "won": stats.won,
        "lost": stats.lost,
        "win_percent": DASH if stats.win_percent is None else f"{stats.win_percent} %",
        "best": DASH if stats.best is None else stats.best,
        "has_best": stats.best is not None,
        "average": DASH if stats.average_seconds is None else format_clock(stats.average_seconds),
    }


# Sin decorador de inicio de sesión: LoginRequiredMiddleware ya deniega el acceso anónimo.
@require_GET
def profile(request):
    # Un intento caducado cuenta como derrota por tiempo de espera aunque aún no lo haya finalizado nadie.
    # Solo afecta al intento propio del visitante y nunca inicia uno nuevo.
    services.finalize_expired(request.user)
    stats = player_stats(request.user)
    rows = [_display_row(level) for level in stats.levels]
    rows.append(_display_row(stats.totals, is_total=True))
    profile = getattr(request.user, "perfil", None)
    audio = {
        "volumen_musica": profile.volumen_musica if profile else 100,
        "volumen_efectos": profile.volumen_efectos if profile else 100,
        "silenciado": profile.silenciado if profile else False,
    }
    return render(
        request,
        "scoring/profile.html",
        {"rows": rows, "has_finished": stats.totals.played > 0, "audio": audio},
    )


# Sin decorador de inicio de sesión: LoginRequiredMiddleware ya deniega el acceso anónimo.
@require_GET
def history(request):
    """Historial paginado de las partidas terminadas del usuario."""
    services.finalize_expired(request.user)
    games = (
        Game.objects.filter(user=request.user)
        .exclude(status=Game.ACTIVE)
        .select_related("level")
        .order_by("-started_at", "-pk")
    )
    page = Paginator(games, 10).get_page(request.GET.get("page"))
    return render(request, "scoring/history.html", {"page": page})


# Sin decorador de inicio de sesión: LoginRequiredMiddleware ya deniega el acceso anónimo.
@require_GET
def leaderboard(request):
    # Solo lectura: un intento caducado de cualquier usuario nunca tiene puntuación, así que no se finaliza nada.
    return render(request, "scoring/leaderboard.html", {"boards": queries.leaderboard(request.user)})
