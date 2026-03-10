import csv
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from django.utils.timezone import make_aware


@dataclass
class ParsedMeter:
    mpan: str
    serial_number: str
    registers: list[str] = field(default_factory=list)


@dataclass
class ParsedReading:
    mpan: str
    serial_number: str
    validation_status: str
    reading_type: str
    register_id: str
    reading_datetime: datetime
    reading: Decimal
    md_reset_datetime: datetime | None
    md_reset_count: int | None
    reading_flag: str
    reading_method: str
    filename: str


@dataclass
class ParseResult:
    meters: list[ParsedMeter] = field(default_factory=list)
    readings: list[ParsedReading] = field(default_factory=list)


def parse_datetime(value: str) -> datetime | None:
    if not value:
        return None
    return make_aware(datetime.strptime(value, "%Y%m%d%H%M%S"))


def parse_row_026(row: list[str]) -> tuple[str, str]:
    """Returns (mpan, validation_status)."""
    return row[1], row[2]


def parse_row_028(row: list[str]) -> tuple[str, str]:
    """Returns (serial_number, reading_type)."""
    return row[1], row[2]


def parse_row_030(
    row: list[str],
    mpan: str,
    serial_number: str,
    validation_status: str,
    reading_type: str,
    filename: str,
) -> ParsedReading:
    return ParsedReading(
        mpan=mpan,
        serial_number=serial_number,
        validation_status=validation_status,
        reading_type=reading_type,
        register_id=row[1],
        reading_datetime=parse_datetime(row[2]),
        reading=Decimal(row[3]),
        md_reset_datetime=parse_datetime(row[4]),
        md_reset_count=int(row[5]) if row[5] else None,
        reading_flag=row[6],
        reading_method=row[7],
        filename=filename,
    )


def parse_flow_file(lines: list[str], filename: str) -> ParseResult:
    reader = csv.reader(lines, delimiter="|")
    result = ParseResult()

    current_meter: ParsedMeter | None = None
    current_mpan: str = ""
    current_validation_status: str = ""
    current_reading_type: str = ""

    for row in reader:
        if len(row) < 2:
            continue

        if row[0] == "026":
            current_mpan, current_validation_status = parse_row_026(row)
            current_meter = ParsedMeter(mpan=current_mpan, serial_number="")

        elif row[0] == "028" and current_meter is not None:
            current_meter.serial_number, current_reading_type = parse_row_028(row)
            result.meters.append(current_meter)

        elif row[0] == "030" and current_meter is not None:
            register_id = row[1]
            if register_id not in current_meter.registers:
                current_meter.registers.append(register_id)

            result.readings.append(
                parse_row_030(
                    row,
                    mpan=current_mpan,
                    serial_number=current_meter.serial_number,
                    validation_status=current_validation_status,
                    reading_type=current_reading_type,
                    filename=filename,
                )
            )

    return result
