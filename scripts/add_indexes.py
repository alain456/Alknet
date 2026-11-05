"""
Script pour ajouter des indexes de performance aux modèles principaux.
Utilisation : python manage.py shell < scripts/add_indexes.py
"""

from django.db import connection

# Vérifier si les indexes existent déjà
def check_index_exists(table_name, index_name):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT COUNT(*)
            FROM information_schema.table_constraints
            WHERE table_name = %s AND constraint_name = %s
        """, [table_name, index_name])
        return cursor.fetchone()[0] > 0

# Créer les indexes
def add_indexes():
    indexes = [
        # Hospital - DoctorProfile
        ('hospital_doctorprofile', 'idx_hospital_doctorprofile_hospital_is_active', 'CREATE INDEX IF NOT EXISTS idx_hospital_doctorprofile_hospital_is_active ON hospital_doctorprofile (hospital_id, is_active)'),
        ('hospital_doctorprofile', 'idx_hospital_doctorprofile_staff_category_is_active', 'CREATE INDEX IF NOT EXISTS idx_hospital_doctorprofile_staff_category_is_active ON hospital_doctorprofile (staff_category, is_active)'),

        # Hospital - Appointment
        ('hospital_appointment', 'idx_hospital_appointment_hospital_time', 'CREATE INDEX IF NOT EXISTS idx_hospital_appointment_hospital_time ON hospital_appointment (hospital_id, appointment_time)'),
        ('hospital_appointment', 'idx_hospital_appointment_doctor_time', 'CREATE INDEX IF NOT EXISTS idx_hospital_appointment_doctor_time ON hospital_appointment (doctor_id, appointment_time)'),
        ('hospital_appointment', 'idx_hospital_appointment_patient_status', 'CREATE INDEX IF NOT EXISTS idx_hospital_appointment_patient_status ON hospital_appointment (patient_id, status)'),
        ('hospital_appointment', 'idx_hospital_appointment_created_at', 'CREATE INDEX IF NOT EXISTS idx_hospital_appointment_created_at ON hospital_appointment (created_at DESC)'),

        # Businesses - Business
        ('businesses_business', 'idx_businesses_business_category_active', 'CREATE INDEX IF NOT EXISTS idx_businesses_business_category_active ON businesses_business (primary_category_id, is_active)'),
        ('businesses_business', 'idx_businesses_business_verification_active', 'CREATE INDEX IF NOT EXISTS idx_businesses_business_verification_active ON businesses_business (verification_status, is_active)'),
        ('businesses_business', 'idx_businesses_business_slug', 'CREATE INDEX IF NOT EXISTS idx_businesses_business_slug ON businesses_business (slug)'),

        # Services - Service
        ('services_service', 'idx_services_service_business_status', 'CREATE INDEX IF NOT EXISTS idx_services_service_business_status ON services_service (business_id, status)'),
        ('services_service', 'idx_services_service_category_status', 'CREATE INDEX IF NOT EXISTS idx_services_service_category_status ON services_service (category_id, status)'),
    ]

    with connection.cursor() as cursor:
        for table, index_name, sql in indexes:
            if not check_index_exists(table, index_name):
                print(f"Creating index {index_name} on {table}...")
                cursor.execute(sql)
                print(f"✓ Index {index_name} created")
            else:
                print(f"○ Index {index_name} already exists on {table}")

    print("\n✅ All indexes processed")

if __name__ == '__main__':
    add_indexes()
