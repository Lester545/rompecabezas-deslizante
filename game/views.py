"""Capa HTTP sobre game.services. Las vistas traducen peticiones y respuestas."""

import json

from django.http import HttpResponseRedirect, JsonResponse
from django.http.response import HttpResponseRedirectBase
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from game import services
from game.models import Game, Level
from game.score import score_breakdown

LEVEL_NOT_FOUND = "Nivel no encontrado"


class HttpResponseSeeOther(HttpResponseRedirectBase):
    status_code = 303


def _game_data(game, now):
    seconds = services.remaining_seconds(game, now) if game.status == Game.ACTIVE else (game.seconds_remaining or 0)
    return {
        "id": game.id,
        "level": game.level.slug,
        "level_name": game.level.name,
        "size": game.level.size,
        "board": game.board,
        "moves_used": game.moves_used,
        "move_limit": game.level.move_limit,
        "seconds_remaining": seconds,
        "remaining_seconds": seconds,
        "status": game.status,
        "loss_reason": game.loss_reason or None,
        "highlight": game.level.order == 1,
    }


def _ended_data(game):
    return {
        "id": game.id,
        "level": game.level.slug,
        "status": game.status,
        "loss_reason": game.loss_reason or None,
    }


def _payload(outcome, now):
    move = None
    if outcome.move is not None:
        move = {
            "tile": outcome.move.tile,
            "valid": outcome.move.valid,
            "tile_in_place": outcome.tile_in_place,
        }
    return {
        "game": _game_data(outcome.game, now),
        "move": move,
        "ended": None if outcome.ended is None else _ended_data(outcome.ended),
        "next_level": None if outcome.next_level is None else outcome.next_level.slug,
        "completed_all": outcome.completed_all,
        "can_switch": outcome.can_switch,
        "score": score_breakdown(outcome.game),
    }


def _json_error(code, status, **extra):
    return JsonResponse({"error": code, **extra}, status=status)


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


@require_GET
def game_state(request, game_id):
    now = timezone.now()
    try:
        outcome = services.state(request.user, game_id, now=now)
    except Game.DoesNotExist:
        return _json_error("not_found", 404)
    return JsonResponse(_payload(outcome, now))


@require_POST
def game_move(request, game_id):
    now = timezone.now()
    game = Game.objects.select_related("level").filter(user=request.user, pk=game_id).first()
    if game is None:
        return _json_error("not_found", 404)
    try:
        body = json.loads(request.body)
    except ValueError:
        return _json_error("bad_request", 400)
    if not isinstance(body, dict):
        return _json_error("bad_request", 400)
    tile, seq = body.get("tile"), body.get("seq")
    if not (_is_int(tile) and _is_int(seq)) or not 1 <= tile < game.level.size**2:
        return _json_error("bad_request", 400)
    try:
        outcome = services.move(request.user, game_id, tile, seq, now=now)
    except Game.DoesNotExist:
        return _json_error("not_found", 404)
    except services.Stale:
        current = services.state(request.user, game_id, now=now)
        return _json_error("stale", 409, **_payload(current, now))
    return JsonResponse(_payload(outcome, now))


@require_POST
def game_abandon(request, game_id):
    now = timezone.now()
    try:
        outcome = services.abandon(request.user, game_id, now=now)
    except Game.DoesNotExist:
        return _json_error("not_found", 404)
    except services.Stale:
        current = services.state(request.user, game_id, now=now)
        return _json_error("stale", 409, **_payload(current, now))
    return JsonResponse(_payload(outcome, now))


def _error_page(request, status, title, message):
    return render(request, "game/error.html", {"title": title, "message": message}, status=status)


def _time_label(seconds):
    return f"{seconds // 60} min" if seconds % 60 == 0 else f"{seconds} s"


def _clock(seconds):
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


@require_GET
def play(request):
    catalog = services.levels_for(request.user)
    rows = [
        {"entry": entry, "time": _time_label(entry.level.time_limit_seconds)}
        for entry in catalog.levels
    ]
    return render(request, "game/levels.html", {"catalog": catalog, "rows": rows})


@require_POST
def game_start(request, slug):
    level = Level.objects.filter(slug=slug).first()
    if level is None:
        return _error_page(request, 404, LEVEL_NOT_FOUND, "Ese nivel no existe.")
    try:
        game = services.start(request.user, level, confirm=request.POST.get("confirmar") == "1")
    except services.ConfirmRequired:
        active = services.levels_for(request.user).active_game
        cancel_url = reverse("game-board", args=[active.level.slug]) if active else reverse("play")
        return render(request, "game/confirm_switch.html", {"level": level, "cancel_url": cancel_url}, status=409)
    return HttpResponseSeeOther(reverse("game-board", args=[game.level.slug]))


@require_GET
def game_board(request, slug):
    level = Level.objects.filter(slug=slug).first()
    if level is None:
        return _error_page(request, 404, LEVEL_NOT_FOUND, "Ese nivel no existe.")
    game_id = (
        Game.objects.filter(user=request.user, level=level, status=Game.ACTIVE)
        .values_list("pk", flat=True)
        .first()
    )
    if game_id is None:
        return HttpResponseRedirect(reverse("play"))
    now = timezone.now()
    try:
        outcome = services.state(request.user, game_id, now=now)
    except Game.DoesNotExist:
        return HttpResponseRedirect(reverse("play"))
    if outcome.game.status != Game.ACTIVE:
        return HttpResponseRedirect(reverse("result", args=[outcome.game.pk]))
    data = _payload(outcome, now)
    game = outcome.game
    profile = getattr(request.user, "perfil", None)
    audio = {
        "volumen_musica": profile.volumen_musica if profile else 100,
        "volumen_efectos": profile.volumen_efectos if profile else 100,
        "silenciado": profile.silenciado if profile else False,
    }
    context = {
        "game": game,
        "level": game.level,
        "state": data,
        "cells": game.board,
        "clock": _clock(data["game"]["seconds_remaining"]),
        "audio": audio,
    }
    return render(request, "game/board.html", context)


@require_GET
def result(request, game_id):
    game = Game.objects.select_related("level").filter(user=request.user, pk=game_id).first()
    if game is None:
        return _error_page(request, 404, "Partida no encontrada", "Esa partida no existe.")
    return render(
        request,
        "game/result.html",
        {
            "game": game,
            "score": score_breakdown(game),
            "duration": game.duration,
        },
    )
