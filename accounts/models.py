from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower
from django.db.models.signals import post_save
from django.dispatch import receiver


class User(AbstractUser):
    """Usuario del proyecto, definido desde el inicio."""

    email = models.EmailField("correo electrónico", unique=True)

    class Meta(AbstractUser.Meta):
        constraints = [
            models.UniqueConstraint(Lower("email"), name="accounts_user_email_ci_unique"),
        ]


class PerfilJugador(models.Model):
    """Preferencias de audio y alias del jugador."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil")
    alias = models.CharField(max_length=40, blank=True)
    volumen_musica = models.PositiveSmallIntegerField(default=100)
    volumen_efectos = models.PositiveSmallIntegerField(default=100)
    silenciado = models.BooleanField(default=False)

    def __str__(self):
        return self.alias or self.user.username


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def crear_perfil(sender, instance, created, **kwargs):
    if created:
        PerfilJugador.objects.get_or_create(user=instance)
