from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('education', '0041_link_admissions_to_school_regimes'),
    ]

    operations = [
        migrations.AddField(
            model_name='admissioncampaign',
            name='available_seats',
            field=models.PositiveIntegerField(
                blank=True,
                help_text='Nombre maximal de candidatures retenues pour cette campagne universitaire. Vide : sans limite.',
                null=True,
                verbose_name='Capacité d’admission',
            ),
        ),
    ]
