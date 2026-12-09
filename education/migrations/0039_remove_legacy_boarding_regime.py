from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('education', '0038_school_regime_crud'),
    ]

    operations = [
        migrations.RemoveField(
            model_name='educationprofile',
            name='boarding_regime',
        ),
    ]
