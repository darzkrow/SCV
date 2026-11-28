from django.core.management.base import BaseCommand, CommandError
from django.core import management

class Command(BaseCommand):
    help = 'Load dummy data fixtures for tenants app.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--fixture',
            type=str,
            default='tenants/fixtures/initial_data.json',
            help='Path to the fixture file relative to the project root.'
        )

    def handle(self, *args, **options):
        fixture_path = options['fixture']
        try:
            self.stdout.write(self.style.NOTICE(f'Loading fixture: {fixture_path}'))
            management.call_command('loaddata', fixture_path)
            self.stdout.write(self.style.SUCCESS('Dummy data loaded successfully.'))
        except CommandError as e:
            raise CommandError(f'Failed to load fixture: {e}')
