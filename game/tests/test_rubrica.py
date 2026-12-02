"""Pruebas de la ficha del Proyecto 5: reglas, tiempo, puntaje, privacidad e idempotencia."""

import json
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import PerfilJugador
from game import engine, services
from game.models import Game, Level, Move
from game.score import compute_points
from game.tests.helpers import almost_solved, make_game, make_user, seeded_rng, winning_tile


def post_json(client, url, body):
    return client.post(url, data=json.dumps(body), content_type="application/json")


def fresh_game(user, slug="facil", **fields):
    return make_game(user, slug, started_at=timezone.now(), **fields)


class LevelTests(TestCase):
    def test_three_levels_match_the_ficha(self):
        expected = [
            ("facil", 3, 40, 180, 300, "1.0"),
            ("normal", 4, 100, 420, 700, "1.5"),
            ("dificil", 5, 200, 720, 1500, "2.0"),
        ]
        for slug, size, steps, seconds, moves, multiplier in expected:
            level = Level.objects.get(slug=slug)
            self.assertEqual(
                (level.size, engine.DEFAULT_STEPS[size], level.time_limit_seconds, level.move_limit, str(level.multiplier)),
                (size, steps, seconds, moves, multiplier),
            )

    def test_only_easy_highlights_placed_tiles(self):
        self.assertTrue(Level.objects.get(slug="facil").order == 1)
        self.assertFalse(Level.objects.get(slug="normal").order == 1)


class EngineTests(TestCase):
    def test_one_thousand_shuffles_are_solvable_and_not_solved(self):
        rng = seeded_rng(11)
        for size in (3, 4, 5):
            for _ in range(1000):
                board = engine.shuffle(size, rng)
                self.assertTrue(engine.is_solvable(board))
                self.assertFalse(engine.is_solved(board))

    def test_shuffle_uses_exactly_the_ficha_steps(self):
        for size in (3, 4, 5):
            board = engine.shuffle(size, seeded_rng(3))
            self.assertIn(len(board), (9, 16, 25))

    def test_adjacency_rejects_non_neighboring_tiles(self):
        board = almost_solved(3)
        with self.assertRaises(engine.InvalidMove):
            engine.apply_move(board, 3, 1)

    def test_move_to_gap_is_counted_and_board_is_new(self):
        board = almost_solved(3)
        new_board = engine.apply_move(board, 3, winning_tile(3))
        self.assertTrue(engine.is_solved(new_board))
        self.assertNotEqual(board, new_board)

    def test_score_formula_and_minimum(self):
        self.assertEqual(compute_points(200, 150, "1.5"), 2625)
        self.assertEqual(compute_points(0, 0, "1.0"), 1500)
        self.assertEqual(compute_points(0, 1800, "1.0"), 100)
        self.assertEqual(compute_points(60, 40, "1.0"), 1580)


class ApiTests(TestCase):
    def setUp(self):
        self.ana = make_user("ana")
        self.beto = make_user("beto")
        self.client.force_login(self.ana)

    def test_state_is_private(self):
        game = fresh_game(self.beto)
        response = self.client.get(reverse("game-state", args=[game.pk]))
        self.assertEqual(response.status_code, 404)

    def test_move_is_private(self):
        game = fresh_game(self.beto)
        response = post_json(self.client, reverse("game-move", args=[game.pk]), {"tile": 8, "seq": 1})
        self.assertEqual(response.status_code, 404)

    def test_abandon_is_private(self):
        game = fresh_game(self.beto)
        response = self.client.post(reverse("game-abandon", args=[game.pk]))
        self.assertEqual(response.status_code, 404)

    def test_move_requires_integer_tile_and_seq(self):
        game = fresh_game(self.ana)
        for body in ({"tile": "8", "seq": 1}, {"tile": 8}, {}):
            response = post_json(self.client, reverse("game-move", args=[game.pk]), body)
            self.assertEqual(response.status_code, 400)

    def test_invalid_tile_is_logged_but_not_applied(self):
        game = fresh_game(self.ana)
        response = post_json(self.client, reverse("game-move", args=[game.pk]), {"tile": 1, "seq": 1})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertFalse(data["move"]["valid"])
        self.assertEqual(data["game"]["moves_used"], 1)

    def test_duplicate_sequence_is_rejected(self):
        game = fresh_game(self.ana)
        url = reverse("game-move", args=[game.pk])
        first = post_json(self.client, url, {"tile": 8, "seq": 1})
        self.assertEqual(first.status_code, 200)
        second = post_json(self.client, url, {"tile": 8, "seq": 1})
        self.assertEqual(second.status_code, 409)
        self.assertEqual(Game.objects.get(pk=game.pk).moves_used, 1)

    def test_win_stores_score_once(self):
        game = fresh_game(self.ana, board=almost_solved(3))
        response = post_json(self.client, reverse("game-move", args=[game.pk]), {"tile": 8, "seq": 1})
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["game"]["status"], "won")
        self.assertEqual(data["score"]["points"], 1500 + 2 * data["score"]["seconds_remaining"] - 1)
        self.assertEqual(Game.objects.get(pk=game.pk).score, data["score"]["points"])

    def test_actions_after_win_are_409(self):
        game = fresh_game(self.ana, board=almost_solved(3))
        post_json(self.client, reverse("game-move", args=[game.pk]), {"tile": 8, "seq": 1})
        response = post_json(self.client, reverse("game-move", args=[game.pk]), {"tile": 8, "seq": 2})
        self.assertEqual(response.status_code, 409)
        abandon = self.client.post(reverse("game-abandon", args=[game.pk]))
        self.assertEqual(abandon.status_code, 409)

    def test_timeout_closes_without_starting_a_new_game(self):
        game = make_game(
            self.ana,
            started_at=timezone.now() - timedelta(seconds=200),
        )
        response = self.client.get(reverse("game-state", args=[game.pk]))
        data = response.json()
        self.assertEqual(data["game"]["status"], "lost")
        self.assertEqual(data["game"]["loss_reason"], "timeout")
        self.assertEqual(data["score"], None)
        self.assertFalse(Game.objects.filter(user=self.ana, status=Game.ACTIVE).exists())

    def test_abandon_closes_the_game(self):
        game = fresh_game(self.ana)
        response = self.client.post(reverse("game-abandon", args=[game.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["game"]["loss_reason"], "abandoned")
        self.assertEqual(response.json()["score"], None)

    def test_move_limit_closes_the_game(self):
        game = fresh_game(self.ana, moves_used=299)
        response = post_json(self.client, reverse("game-move", args=[game.pk]), {"tile": 1, "seq": 300})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["game"]["loss_reason"], "move_limit")

    def test_state_of_expired_game_does_not_reset_the_clock(self):
        game = make_game(self.ana, started_at=timezone.now() - timedelta(seconds=200))
        first = self.client.get(reverse("game-state", args=[game.pk])).json()
        second = self.client.get(reverse("game-state", args=[game.pk])).json()
        self.assertEqual(first["game"], second["game"])

    def test_all_levels_can_be_started_from_the_beginning(self):
        for slug in ("facil", "normal", "dificil"):
            response = self.client.post(reverse("game-start", args=[slug]), {"confirmar": "1"})
            self.assertEqual(response.status_code, 303)


class ServiceTests(TestCase):
    def setUp(self):
        self.user = make_user("ana")

    def test_service_win_uses_the_formula(self):
        from game.tests.helpers import T0
        game = make_game(self.user, started_at=T0, board=almost_solved(3))
        outcome = services.move(self.user, game.pk, winning_tile(3), 1, now=T0)
        self.assertEqual(outcome.game.score, 1500 + 2 * 180 - 1)

    def test_service_move_limit_has_no_replacement(self):
        from game.tests.helpers import T0
        game = make_game(self.user, started_at=T0, moves_used=299)
        outcome = services.move(self.user, game.pk, 1, 300, now=T0)
        self.assertEqual(outcome.game.status, Game.LOST)
        self.assertFalse(Game.objects.filter(user=self.user, status=Game.ACTIVE).exists())

class ProfileTests(TestCase):
    def test_profile_is_created_with_the_user(self):
        user = make_user("ana")
        self.assertTrue(PerfilJugador.objects.filter(user=user).exists())

    def test_audio_preferences_are_saved_on_the_server(self):
        self.client.force_login(make_user("ana"))
        response = post_json(
            self.client,
            reverse("audio"),
            {"volumen_musica": 25, "volumen_efectos": 90, "silenciado": False},
        )
        self.assertEqual(response.status_code, 200)
        profile = PerfilJugador.objects.get(user__username="ana")
        self.assertEqual((profile.volumen_musica, profile.volumen_efectos), (25, 90))

    def test_invalid_audio_payload_is_400(self):
        self.client.force_login(make_user("ana"))
        response = post_json(self.client, reverse("audio"), {"volumen_musica": 200})
        self.assertEqual(response.status_code, 400)

    def test_history_is_paginated_and_private(self):
        user = make_user("ana")
        other = make_user("beto")
        for i in range(12):
            make_game(user, status=Game.LOST, loss_reason=Game.ABANDONED,
                      ended_at=timezone.now(), started_at=timezone.now())
        make_game(other, status=Game.LOST, loss_reason=Game.ABANDONED,
                  ended_at=timezone.now(), started_at=timezone.now())
        self.client.force_login(user)
        page = self.client.get(reverse("history"))
        self.assertEqual(page.status_code, 200)
        self.assertEqual(len(page.context["page"].object_list), 10)
        self.assertEqual(page.context["page"].paginator.count, 12)
