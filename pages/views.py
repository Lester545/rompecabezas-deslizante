from django.contrib.auth.decorators import login_not_required
from django.views.generic import TemplateView

# Páginas públicas de entrada: se excluyen explícitamente de LoginRequiredMiddleware.
home = login_not_required(TemplateView.as_view(template_name="pages/home.html"))
instructions = login_not_required(TemplateView.as_view(template_name="pages/instructions.html"))

# Las páginas protegidas están en sus propias apps: Jugar en game/urls.py, Perfil y
# Clasificación en scoring/urls.py. Aquí no hay exclusión a propósito.
