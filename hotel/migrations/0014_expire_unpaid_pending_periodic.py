from django.db import migrations


def create_expire_periodic_task(apps, schema_editor):
    IntervalSchedule = apps.get_model('django_celery_beat', 'IntervalSchedule')
    PeriodicTask = apps.get_model('django_celery_beat', 'PeriodicTask')
    interval, _ = IntervalSchedule.objects.get_or_create(
        every=1,
        period='hours',
        defaults={'every': 1, 'period': 'hours'},
    )
    PeriodicTask.objects.get_or_create(
        name='Hotel — expiration des réservations impayées',
        defaults={
            'task': 'hotel.tasks.expire_unpaid_pending_reservations',
            'interval': interval,
            'enabled': True,
            'description': 'PENDING impayées > HOTEL_PENDING_EXPIRY_HOURS → EXPIRED',
        },
    )


def delete_expire_periodic_task(apps, schema_editor):
    PeriodicTask = apps.get_model('django_celery_beat', 'PeriodicTask')
    PeriodicTask.objects.filter(
        name='Hotel — expiration des réservations impayées',
    ).delete()


class Migration(migrations.Migration):
    dependencies = [
        ('hotel', '0013_reservation_extras_room_highlights_room_name_and_more'),
        ('django_celery_beat', '0019_alter_periodictasks_options'),
    ]

    operations = [
        migrations.RunPython(create_expire_periodic_task, delete_expire_periodic_task),
    ]
