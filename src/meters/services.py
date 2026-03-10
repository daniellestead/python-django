from dataclasses import dataclass

from django.db import IntegrityError, transaction
from django.utils import timezone

from meters.models import Meter, MeterReading
from meters.parsers import ParseResult, ParsedMeter, ParsedReading


@dataclass
class ImportResult:
    success_count: int = 0
    duplicate_count: int = 0
    error_count: int = 0


def _upsert_meter(parsed_meter: ParsedMeter) -> Meter:
    meter, created = Meter.objects.get_or_create(
        serial_number=parsed_meter.serial_number,
        defaults={
            "mpan": parsed_meter.mpan,
            "registers": parsed_meter.registers,
            "created_at": timezone.now(),
        },
    )
    if not created:
        existing = meter.registers or []
        new_registers = [r for r in parsed_meter.registers if r not in existing]
        if new_registers:
            meter.registers = existing + new_registers
            meter.save()
    return meter


def _insert_reading(parsed_reading: ParsedReading) -> None:
    MeterReading.objects.create(
        mpan=parsed_reading.mpan,
        validation_status=parsed_reading.validation_status,
        serial_number_id=parsed_reading.serial_number,
        reading_type=parsed_reading.reading_type,
        register_id=parsed_reading.register_id,
        reading_datetime=parsed_reading.reading_datetime,
        reading=parsed_reading.reading,
        md_reset_datetime=parsed_reading.md_reset_datetime,
        md_reset_count=parsed_reading.md_reset_count,
        reading_flag=parsed_reading.reading_flag,
        reading_method=parsed_reading.reading_method,
        filename=parsed_reading.filename,
        created_at=timezone.now(),
    )


def import_readings(parse_result: ParseResult) -> ImportResult:
    result = ImportResult()

    with transaction.atomic():
        for parsed_meter in parse_result.meters:
            _upsert_meter(parsed_meter)

    for parsed_reading in parse_result.readings:
        try:
            with transaction.atomic():
                _insert_reading(parsed_reading)
            result.success_count += 1
        except IntegrityError:
            result.duplicate_count += 1
        except Exception:
            result.error_count += 1

    return result
