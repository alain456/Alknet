from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('education', '0036_payment_bordereau'),
    ]

    operations = [
        migrations.AlterField(
            model_name='educationprofile',
            name='boarding_regime',
            field=models.CharField(
                blank=True,
                choices=[
                    ('INTERNAT', "Internes — filles et garçons restent, mangent et dorment à l'école"),
                    ('EXTERNE', 'Externes — les élèves rentrent à la maison chaque jour'),
                    ('MIXTE', "Mixte — internes et externes à l'école"),
                    ('FILLES_INTERNES', 'Internat pour les filles, garçons externes'),
                    ('GARCONS_INTERNES', 'Internat pour les garçons, filles externes'),
                ],
                default='',
                help_text='Internat, externe, mixte, ou internat réservé aux filles ou aux garçons.',
                max_length=32,
                verbose_name='Régime',
            ),
        ),
    ]
