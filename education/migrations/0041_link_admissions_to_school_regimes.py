import re
import unicodedata

from django.db import migrations, models
import django.db.models.deletion


def _class_token(value):
    normalized = unicodedata.normalize('NFKD', str(value).lower())
    without_accents = ''.join(
        character for character in normalized
        if not unicodedata.combining(character)
    )
    return re.sub(r'[^a-z0-9]', '', without_accents)


def migrate_regime_class_links(apps, schema_editor):
    SchoolRegime = apps.get_model('education', 'SchoolRegime')
    AdmissionCampaign = apps.get_model('education', 'AdmissionCampaign')
    database = schema_editor.connection.alias

    for regime in SchoolRegime.objects.using(database).exclude(
        applicable_classes=[],
    ).iterator():
        classes = regime.applicable_classes
        if not isinstance(classes, list) or not classes:
            continue
        for campaign in AdmissionCampaign.objects.using(database).filter(
            business_id=regime.business_id,
            program__isnull=True,
        ).iterator():
            plan = campaign.enrollment_plan or []
            updated = False
            new_plan = []
            for row in plan:
                if not isinstance(row, dict):
                    new_plan.append(row)
                    continue
                aliases = {
                    _class_token(value)
                    for value in (row.get('year'), row.get('label'), row.get('section'))
                    if value
                }
                if row.get('section') and row.get('year'):
                    aliases.add(_class_token(f"{row['section']}{row['year']}"))
                matches = False
                for item in classes:
                    values = (
                        [item.get('value'), item.get('label')]
                        if isinstance(item, dict)
                        else [item]
                    )
                    for value in values:
                        if not value:
                            continue
                        token = _class_token(value)
                        if token in aliases:
                            matches = True
                            break
                        if row.get('track') == 'ECOFO':
                            numbered_class = re.fullmatch(
                                r'(\d+)\s*(?:e|er|ere|eme)?',
                                str(value).lower().replace('è', 'e'),
                            )
                            if numbered_class and numbered_class.group(1) == str(row.get('year')):
                                matches = True
                                break
                    if matches:
                        break
                regime_ids = list(row.get('regime_ids') or [])
                if matches and str(regime.pk) not in {str(item) for item in regime_ids}:
                    regime_ids.append(str(regime.pk))
                    row = {**row, 'regime_ids': regime_ids}
                    updated = True
                new_plan.append(row)
            if updated:
                campaign.enrollment_plan = new_plan
                campaign.save(using=database, update_fields=['enrollment_plan'])


class Migration(migrations.Migration):

    dependencies = [
        ('education', '0040_school_regime_practical_details'),
    ]

    operations = [
        migrations.RunPython(migrate_regime_class_links, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='schoolregime',
            name='applicable_classes',
        ),
        migrations.RemoveField(
            model_name='schoolregime',
            name='available_places',
        ),
        migrations.AddField(
            model_name='enrollmentapplication',
            name='school_regime',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='applications',
                to='education.schoolregime',
            ),
        ),
    ]
