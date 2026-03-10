from django.core.management.base import BaseCommand, CommandError

from meters.parsers import parse_flow_file
from meters.services import import_readings


class Command(BaseCommand):
    help = "Import a meter reading flow file"

    def add_arguments(self, parser) -> None:
        parser.add_argument("filename", type=str)

    def handle(self, *args, **options) -> None:
        filename: str = options["filename"]

        try:
            with open(filename, newline="") as f:
                lines = f.read().splitlines()
        except FileNotFoundError:
            raise CommandError(f"File not found: {filename}")

        parse_result = parse_flow_file(lines, filename=filename)
        result = import_readings(parse_result)

        self.stdout.write(self.style.SUCCESS(f"Imported {result.success_count} meter reading(s)"))
        if result.duplicate_count > 0:
            self.stdout.write(self.style.WARNING(f"Ignored {result.duplicate_count} duplicate meter reading(s)"))
        if result.error_count > 0:
            self.stdout.write(self.style.ERROR(f"Failed to import {result.error_count} meter reading(s)"))