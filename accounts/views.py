import json

from django.conf import settings
from django.contrib.auth import login
from django.contrib.auth.decorators import login_not_required
from django.contrib.auth.views import LoginView, LogoutView
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .forms import SignupForm
from .models import PerfilJugador


@login_not_required
def signup(request):
    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect(settings.LOGIN_REDIRECT_URL)
    else:
        form = SignupForm()
    return render(request, "accounts/signup.html", {"form": form})


# Las vistas de Django se excluyen explícitamente de LoginRequiredMiddleware para que su
# carácter público nunca dependa de los valores por defecto del framework. LogoutView rechaza GET con 405.
login_view = login_not_required(LoginView.as_view())
logout_view = login_not_required(LogoutView.as_view())


def _volume(value):
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 100


@require_POST
def audio(request):
    """Guarda silencio y volúmenes separados en el perfil del usuario."""
    try:
        body = json.loads(request.body)
    except ValueError:
        return JsonResponse({"ok": False, "error": "solicitud_invalida"}, status=400)
    if not isinstance(body, dict):
        return JsonResponse({"ok": False, "error": "solicitud_invalida"}, status=400)
    music = body.get("volumen_musica")
    effects = body.get("volumen_efectos")
    muted = body.get("silenciado")
    if not (_volume(music) and _volume(effects)) or not isinstance(muted, bool):
        return JsonResponse({"ok": False, "error": "solicitud_invalida"}, status=400)
    profile, _ = PerfilJugador.objects.get_or_create(user=request.user)
    profile.volumen_musica = music
    profile.volumen_efectos = effects
    profile.silenciado = muted
    profile.save(update_fields=["volumen_musica", "volumen_efectos", "silenciado"])
    return JsonResponse(
        {
            "ok": True,
            "volumen_musica": profile.volumen_musica,
            "volumen_efectos": profile.volumen_efectos,
            "silenciado": profile.silenciado,
        }
    )

