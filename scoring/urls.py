from django.urls import path

from . import views

urlpatterns = [
    path("perfil/", views.profile, name="profile"),
    path("historial/", views.history, name="history"),
    path("clasificacion/", views.leaderboard, name="leaderboard"),
]
