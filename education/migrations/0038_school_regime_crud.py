import uuid

from django.db import migrations, models
import django.db.models.deletion
from django.utils import timezone


OLD_REGIMES = {
    'INTERNAT': {
        'name': 'Internat',
        'description': 'Les élèves restent à l’école.',
        'housing': 'Hébergement à l’école.',
        'meals': 'Repas à l’école.',
        'schedule': 'Pendant l’année scolaire.',
    },
    'EXTERNE': {
        'name': 'Externat',
        'description': 'Les élèves rentrent à la maison chaque jour.',
        'housing': 'Pas d’hébergement à l’école.',
        'meals': 'À préciser par l’école.',
        'schedule': 'Retour à la maison chaque jour.',
    },
    'MIXTE': {
        'name': 'Régime mixte',
        'description': 'L’école accueille des élèves internes et externes.',
        'housing': 'Hébergement proposé aux élèves internes.',
        'meals': 'À préciser par l’école.',
        'schedule': 'Selon le statut de l’élève.',
    },
    'FILLES_INTERNES': {
        'name': 'Filles internes, garçons externes',
        'description': 'Les filles sont logées à l’école ; les garçons rentrent chez eux.',
        'housing': 'Hébergement réservé aux filles.',
        'meals': 'À préciser par l’école.',
        'schedule': 'Les garçons rentrent chaque jour.',
    },
    'GARCONS_INTERNES': {
        'name': 'Garçons internes, filles externes',
        'description': 'Les garçons sont logés à l’école ; les filles rentrent chez elles.',
        'housing': 'Hébergement réservé aux garçons.',
        'meals': 'À préciser par l’école.',
        'schedule': 'Les filles rentrent chaque jour.',
    },
}

RLS_SQL = """
GRANT ALL ON education_schoolregime TO isoko_app;
ALTER TABLE education_schoolregime ENABLE ROW LEVEL SECURITY;
CREATE POLICY education_school_regime_read ON education_schoolregime
  FOR SELECT USING (
    isoko_tenant_match(business_id)
    OR EXISTS (
      SELECT 1 FROM education_educationprofile p
      WHERE p.business_id = education_schoolregime.business_id
        AND p.publication_status = 'PUBLISHED'
    )
  );
CREATE POLICY education_school_regime_write ON education_schoolregime
  FOR ALL USING (isoko_tenant_match(business_id))
  WITH CHECK (isoko_tenant_match(business_id));
"""

REVERSE_RLS_SQL = """
DROP POLICY IF EXISTS education_school_regime_write ON education_schoolregime;
DROP POLICY IF EXISTS education_school_regime_read ON education_schoolregime;
ALTER TABLE education_schoolregime DISABLE ROW LEVEL SECURITY;
"""

def enable_school_regime_rls(apps, schema_editor):
    if schema_editor.connection.vendor == 'postgresql':
        schema_editor.execute(RLS_SQL)


def disable_school_regime_rls(apps, schema_editor):
    if schema_editor.connection.vendor == 'postgresql':
        schema_editor.execute(REVERSE_RLS_SQL)


def migrate_existing_regimes(apps, schema_editor):
    EducationProfile = apps.get_model('education', 'EducationProfile')
    SchoolRegime = apps.get_model('education', 'SchoolRegime')
    database = schema_editor.connection.alias
    profiles = EducationProfile.objects.using(database).select_related(
        'business', 'business__primary_category',
    ).exclude(boarding_regime='')
    for profile in profiles.iterator():
        if getattr(profile.business.primary_category, 'slug', '') != 'ecole':
            continue
        fields = OLD_REGIMES.get(profile.boarding_regime)
        if not fields:
            continue
        SchoolRegime.objects.using(database).get_or_create(
            business_id=profile.business_id,
            name=fields['name'],
            defaults={
                'id': uuid.uuid4(),
                **fields,
                'created_at': timezone.now(),
                'updated_at': timezone.now(),
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ('education', '0037_boarding_regime_labels'),
    ]

    operations = [
        migrations.CreateModel(
            name='SchoolRegime',
            fields=[
                ('id', models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ('name', models.CharField(max_length=120)),
                ('description', models.TextField(blank=True, default='')),
                ('housing', models.TextField(blank=True, default='')),
                ('meals', models.TextField(blank=True, default='')),
                ('schedule', models.CharField(blank=True, default='', max_length=255)),
                ('created_at', models.DateTimeField(default=timezone.now)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('business', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='education_school_regimes',
                    to='businesses.business',
                )),
            ],
            options={
                'verbose_name': 'Régime scolaire',
                'ordering': ['name', 'created_at'],
            },
        ),
        migrations.AddConstraint(
            model_name='schoolregime',
            constraint=models.UniqueConstraint(
                fields=('business', 'name'),
                name='uniq_school_regime_per_business',
            ),
        ),
        migrations.RunPython(migrate_existing_regimes, migrations.RunPython.noop),
        migrations.RunPython(enable_school_regime_rls, disable_school_regime_rls),
    ]
