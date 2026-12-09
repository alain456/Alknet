from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('hotel', '0011_reservation_payment_token'),
    ]

    operations = [
        migrations.AddField(
            model_name='room',
            name='description',
            field=models.TextField(blank=True, default=''),
        ),
        migrations.AddField(
            model_name='room',
            name='photos',
            field=models.JSONField(blank=True, default=list),
        ),
    ]
