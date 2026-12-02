from django.core.paginator import Paginator
from django.shortcuts import render
from django.views.decorators.http import require_GET

from game import services
from game.models import Game

from . import queries
from .queries import format_clock, player_stats

DASH = "—"


def _display_row(stats, *, is_total=False):
    """One table row as strings. Counts show 0 and the rest show a dash when empty."""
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


# No login decorator: LoginRequiredMiddleware already denies anonymous access.
@require_GET
def profile(request):
    # An expired attempt counts as a timeout loss even if nothing finalized it yet.
    # It only touches the viewer's own attempt and never starts a new one.
    services.finalize_expired(request.user)
    stats = player_stats(request.user)
    rows = [_display_row(level) for level in stats.levels]
    rows.append(_display_row(stats.totals, is_total=True))
    profile = getattr(request.user, "perfil", None)
    audio = {
        "volumen_musica": profile.volumen_musica if profile else 60,
        "volumen_efectos": profile.volumen_efectos if profile else 80,
        "silenciado": profile.silenciado if profile else False,
    }
    return render(
        request,
        "scoring/profile.html",
        {"rows": rows, "has_finished": stats.totals.played > 0, "audio": audio},
    )


# No login decorator: LoginRequiredMiddleware already denies anonymous access.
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


# No login decorator: LoginRequiredMiddleware already denies anonymous access.
@require_GET
def leaderboard(request):
    # Read-only: an expired attempt of any user never has a score, so nothing is finalized.
    return render(request, "scoring/leaderboard.html", {"boards": queries.leaderboard(request.user)})
