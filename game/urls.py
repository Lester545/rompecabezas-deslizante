from django.urls import path

from . import views

urlpatterns = [
    path("", views.play, name="play"),
    path("api/partidas/<int:game_id>/", views.game_state, name="game-state"),
    path("api/partidas/<int:game_id>/mover/", views.game_move, name="game-move"),
    path("api/partidas/<int:game_id>/abandonar/", views.game_abandon, name="game-abandon"),
    path("<int:game_id>/resultado/", views.result, name="result"),
    path("<slug:slug>/empezar/", views.game_start, name="game-start"),
    path("<slug:slug>/", views.game_board, name="game-board"),
]
