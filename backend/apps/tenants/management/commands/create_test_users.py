from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model
from apps.tenants.models import Organizacion, Sede, Departamento, UsuarioSede

User = get_user_model()

class Command(BaseCommand):
    help = 'Create test users with known passwords for development/testing. Creates all required data from scratch.'

    def handle(self, *args, **options):
        # Use existing organization (created by migrations/tests)
        org = Organizacion.objects.first()
        if not org:
            self.stdout.write(self.style.ERROR('No organization found. Run migrations first.'))
            return
        
        self.stdout.write(f'Using organization: {org.nombre} (RIF: {org.rif})')
        
        # Get or create sedes
        sede_central, _ = Sede.objects.get_or_create(
            codigo="HV-CEN",
            defaults={
                "organizacion": org,
                "nombre": "Planta Central",
                "direccion": "Av. Central 101",
                "ciudad": "Caracas",
                "estado": "Distrito Capital",
                "timezone": "America/Caracas",
                "activa": True,
            }
        )
        
        sede_norte, _ = Sede.objects.get_or_create(
            codigo="HV-EST",
            defaults={
                "organizacion": org,
                "nombre": "Estación Norte",
                "direccion": "Calle Norte 50",
                "ciudad": "Maracaibo",
                "estado": "Zulia",
                "timezone": "America/Caracas",
                "activa": True,
            }
        )
        
        sede_lara, _ = Sede.objects.get_or_create(
            codigo="HV-LARA",
            defaults={
                "organizacion": org,
                "nombre": "Sede Lara",
                "direccion": "Calle Libertador 200",
                "ciudad": "Barquisimeto",
                "estado": "Lara",
                "timezone": "America/Caracas",
                "activa": True,
            }
        )
        
        # Get or create departments
        depto_seguridad, _ = Departamento.objects.get_or_create(
            codigo="SEC",
            sede=sede_central,
            defaults={"nombre": "Seguridad", "activo": True}
        )
        
        depto_rrhh, _ = Departamento.objects.get_or_create(
            codigo="RRHH",
            sede=sede_central,
            defaults={"nombre": "Recursos Humanos", "activo": True}
        )
        
        depto_ing, _ = Departamento.objects.get_or_create(
            codigo="ING-MT",
            sede=sede_central,
            defaults={"nombre": "Ingeniería y Mantenimiento", "activo": True}
        )

        # Define test users with passwords
        test_users = [
            {
                "username": "superadmin",
                "email": "superadmin@hidroven.gob.ve",
                "password": "SuperAdmin123!",
                "nombre_completo": "Super Administrador",
                "rol_global": "super_admin",
                "organizacion": org,
                "is_staff": True,
                "is_superuser": True,
                "sedes": [
                    (sede_central, "admin_sede"),
                    (sede_norte, "admin_sede"),
                    (sede_lara, "admin_sede"),
                ],
            },
            {
                "username": "admin_cen",
                "email": "admin.cen@hidroven.gob.ve",
                "password": "Admin123!",
                "nombre_completo": "Admin Planta Central",
                "rol_global": "por_sede",
                "organizacion": org,
                "sedes": [
                    (sede_central, "admin_sede"),
                    (sede_norte, "admin_sede"),
                ],
            },
            {
                "username": "recepcion_cen",
                "email": "recepcion.cen@hidroven.gob.ve",
                "password": "Recepcion123!",
                "nombre_completo": "Recepcionista Central",
                "rol_global": "por_sede",
                "organizacion": org,
                "sedes": [(sede_central, "recepcion")],
            },
            {
                "username": "seguridad_cen",
                "email": "seguridad.cen@hidroven.gob.ve",
                "password": "Seguridad123!",
                "nombre_completo": "Oficial Seguridad Central",
                "rol_global": "por_sede",
                "organizacion": org,
                "sedes": [(sede_central, "seguridad")],
            },
            {
                "username": "auditor_cen",
                "email": "auditor.cen@hidroven.gob.ve",
                "password": "Auditor123!",
                "nombre_completo": "Auditor Central",
                "rol_global": "por_sede",
                "organizacion": org,
                "sedes": [(sede_central, "auditor_local")],
            },
            {
                "username": "auditor_global",
                "email": "auditor.global@hidroven.gob.ve",
                "password": "AuditorGlobal123!",
                "nombre_completo": "Auditor Global Corporativo",
                "rol_global": "auditor_global",
                "organizacion": org,
                "sedes": [],
            },
            {
                "username": "anfitrion_cen",
                "email": "anfitrion.cen@hidroven.gob.ve",
                "password": "Anfitrion123!",
                "nombre_completo": "Anfitrión Ingeniería",
                "rol_global": "por_sede",
                "organizacion": org,
                "sedes": [(sede_central, "anfitrion")],
            },
            {
                "username": "seguridad_norte",
                "email": "seguridad.norte@hidroven.gob.ve",
                "password": "Seguridad123!",
                "nombre_completo": "Oficial Seguridad Norte",
                "rol_global": "por_sede",
                "organizacion": org,
                "sedes": [(sede_norte, "seguridad")],
            },
            {
                "username": "recepcion_norte",
                "email": "recepcion.norte@hidroven.gob.ve",
                "password": "Recepcion123!",
                "nombre_completo": "Recepcionista Norte",
                "rol_global": "por_sede",
                "organizacion": org,
                "sedes": [(sede_norte, "recepcion")],
            },
        ]

        created_count = 0
        for user_data in test_users:
            sedes = user_data.pop("sedes", [])
            user, created = User.objects.get_or_create(
                username=user_data["username"],
                defaults=user_data
            )
            if created:
                user.set_password(user_data["password"])
                user.save()
                created_count += 1
                self.stdout.write(self.style.SUCCESS(f'Created user: {user.username}'))
            else:
                # Update password for existing user
                user.set_password(user_data["password"])
                user.save()
                self.stdout.write(self.style.WARNING(f'Updated password for: {user.username}'))

            # Assign sede roles
            for sede, rol in sedes:
                UsuarioSede.objects.update_or_create(
                    usuario=user,
                    sede=sede,
                    defaults={"rol": rol}
                )
                self.stdout.write(f'  → Assigned {rol} at {sede.codigo}')

        self.stdout.write(self.style.SUCCESS(f'\nTotal users created/updated: {created_count}'))
        self.stdout.write('\n=== TEST CREDENTIALS ===')
        self.stdout.write('All passwords end with "123!"')
        self.stdout.write('Username format: {role}_{sede_code}')
        self.stdout.write('\nAvailable users:')
        for u in test_users:
            self.stdout.write(f'  {u["username"]} / {u["password"]} ({u["rol_global"]})')