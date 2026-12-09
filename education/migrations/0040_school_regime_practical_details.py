from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('education', '0039_remove_legacy_boarding_regime'),
    ]

    operations = [
        migrations.AddField(
            model_name='schoolregime',
            name='registration_fee_bif',
            field=models.PositiveIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='schoolregime',
            name='monthly_fee_bif',
            field=models.PositiveIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='schoolregime',
            name='housing_included',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='schoolregime',
            name='housing_fee_bif',
            field=models.PositiveIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='schoolregime',
            name='meals_included',
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name='schoolregime',
            name='meals_fee_bif',
            field=models.PositiveIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='schoolregime',
            name='applicable_classes',
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.AddField(
            model_name='schoolregime',
            name='available_places',
            field=models.PositiveIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='schoolregime',
            name='conditions',
            field=models.TextField(blank=True, default=''),
        ),
    ]
