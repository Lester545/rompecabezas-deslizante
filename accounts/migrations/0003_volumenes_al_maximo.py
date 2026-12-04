from django.db import migrations, models


def set_volumes_to_max(apps, schema_editor):
    PerfilJugador = apps.get_model("accounts", "PerfilJugador")
    PerfilJugador.objects.update(volumen_musica=100, volumen_efectos=100)


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_perfiljugador"),
    ]

    operations = [
        migrations.AlterField(
            model_name="perfiljugador",
            name="volumen_musica",
            field=models.PositiveSmallIntegerField(default=100),
        ),
        migrations.AlterField(
            model_name="perfiljugador",
            name="volumen_efectos",
            field=models.PositiveSmallIntegerField(default=100),
        ),
        migrations.RunPython(set_volumes_to_max, migrations.RunPython.noop),
    ]
