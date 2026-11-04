from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('services', '0009_contact_dossier'),
    ]

    operations = [
        migrations.AlterField(
            model_name='contactrequest',
            name='status',
            field=models.CharField(
                choices=[
                    ('NEW', 'Nouvelle'),
                    ('IN_PROGRESS', 'En cours'),
                    ('REPLIED', 'Répondue'),
                    ('REFUSED', 'Refusée'),
                    ('CLOSED', 'Clôturée'),
                ],
                default='NEW',
                max_length=20,
            ),
        ),
    ]
