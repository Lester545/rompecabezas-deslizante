from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from accounts.models import PerfilJugador

USERNAME = "jugador_prueba"
EMAIL = "jugador_prueba@g5.local"
PASSWORD = "Demo-G5-2026aB!"


class Command(BaseCommand):
    help = "Crea el usuario de demostración indicado en el README."

    def handle(self, *args, **options):
        User = get_user_model()
        user, created = User.objects.get_or_create(
            username=USERNAME,
            defaults={"email": EMAIL, "is_active": True},
        )
        if created:
            user.set_password(PASSWORD)
            user.save(update_fields=["password"])
            PerfilJugador.objects.get_or_create(user=user)
            self.stdout.write(self.style.SUCCESS(f"Usuario creado: {USERNAME} / {PASSWORD}"))
        else:
            self.stdout.write(f"El usuario {USERNAME} ya existe.")
