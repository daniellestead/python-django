import tempfile
from datetime import datetime
from decimal import Decimal

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone
from django.utils.timezone import make_aware

from meters.models import Meter, MeterReading
from meters.parsers import ParsedMeter, ParsedReading, ParseResult, parse_datetime, parse_flow_file, parse_row_026, parse_row_028, parse_row_030
from meters.services import ImportResult, _upsert_meter, import_readings


# ---------------------------------------------------------------------------
# Parser unit tests
# ---------------------------------------------------------------------------

class ParseDatetimeTests(TestCase):

    def test_returns_none_for_empty_string(self):
        self.assertIsNone(parse_datetime(""))

    def test_parses_valid_datetime_string(self):
        result = parse_datetime("20260212000000")
        self.assertEqual(result, make_aware(datetime(2026, 2, 12, 0, 0, 0)))


class ParseRow026Tests(TestCase):

    def test_extracts_mpan_and_validation_status(self):
        row = ["026", "MPAN123", "V", ""]
        mpan, validation_status = parse_row_026(row)
        self.assertEqual(mpan, "MPAN123")
        self.assertEqual(validation_status, "V")


class ParseRow028Tests(TestCase):

    def test_extracts_serial_number_and_reading_type(self):
        row = ["028", "SERIAL456", "D", ""]
        serial_number, reading_type = parse_row_028(row)
        self.assertEqual(serial_number, "SERIAL456")
        self.assertEqual(reading_type, "D")


class ParseRow030Tests(TestCase):

    def _make_row(self, register_id="S", dt="20260212000000", reading="123.0",
                  md_dt="", md_count="", flag="V", method="N"):
        return ["030", register_id, dt, reading, md_dt, md_count, flag, method]

    def test_extracts_all_fields(self):
        row = self._make_row()
        result = parse_row_030(row, mpan="M", serial_number="S", validation_status="V",
                               reading_type="D", filename="test.uff")
        self.assertEqual(result.register_id, "S")
        self.assertEqual(result.reading_datetime, make_aware(datetime(2026, 2, 12)))
        self.assertEqual(result.reading, Decimal("123.0"))
        self.assertEqual(result.reading_flag, "V")
        self.assertEqual(result.reading_method, "N")
        self.assertEqual(result.filename, "test.uff")

    def test_nullable_md_fields_are_none_when_empty(self):
        row = self._make_row(md_dt="", md_count="")
        result = parse_row_030(row, mpan="M", serial_number="S", validation_status="V",
                               reading_type="D", filename="test.uff")
        self.assertIsNone(result.md_reset_datetime)
        self.assertIsNone(result.md_reset_count)

    def test_nullable_md_fields_are_parsed_when_present(self):
        row = self._make_row(md_dt="20260101120000", md_count="3")
        result = parse_row_030(row, mpan="M", serial_number="S", validation_status="V",
                               reading_type="D", filename="test.uff")
        self.assertEqual(result.md_reset_datetime, make_aware(datetime(2026, 1, 1, 12, 0, 0)))
        self.assertEqual(result.md_reset_count, 3)

    def test_propagates_context_fields(self):
        row = self._make_row()
        result = parse_row_030(row, mpan="MPAN999", serial_number="SER999",
                               validation_status="F", reading_type="R", filename="f.uff")
        self.assertEqual(result.mpan, "MPAN999")
        self.assertEqual(result.serial_number, "SER999")
        self.assertEqual(result.validation_status, "F")
        self.assertEqual(result.reading_type, "R")


class ParseFlowFileTests(TestCase):

    def _parse(self, content: str) -> ParseResult:
        return parse_flow_file(content.splitlines(), filename="test.uff")

    def test_parses_single_meter_and_readings(self):
        content = "026|MPAN1|V|\n028|SER1|D|\n030|S|20260212000000|100.0|||T|N|\n"
        result = self._parse(content)
        self.assertEqual(len(result.meters), 1)
        self.assertEqual(len(result.readings), 1)
        self.assertEqual(result.meters[0].mpan, "MPAN1")
        self.assertEqual(result.meters[0].serial_number, "SER1")

    def test_collects_registers_from_030_rows(self):
        content = "026|M|V|\n028|S|D|\n030|A|20260212000000|1.0|||T|N|\n030|B|20260212000000|2.0|||T|N|\n"
        result = self._parse(content)
        self.assertEqual(result.meters[0].registers, ["A", "B"])

    def test_does_not_duplicate_registers(self):
        content = "026|M|V|\n028|S|D|\n030|A|20260212000000|1.0|||T|N|\n030|A|20260213000000|2.0|||T|N|\n"
        result = self._parse(content)
        self.assertEqual(result.meters[0].registers, ["A"])

    def test_skips_short_rows(self):
        content = "026|M|V|\n028|S|D|\n\n030|S|20260212000000|1.0|||T|N|\n"
        result = self._parse(content)
        self.assertEqual(len(result.readings), 1)

    def test_030_before_026_is_ignored(self):
        content = "030|S|20260212000000|1.0|||T|N|\n026|M|V|\n028|S|D|\n"
        result = self._parse(content)
        self.assertEqual(len(result.readings), 0)

    def test_parses_multiple_meter_blocks(self):
        content = (
            "026|M1|V|\n028|S1|D|\n030|A|20260212000000|1.0|||T|N|\n"
            "026|M2|V|\n028|S2|D|\n030|B|20260212000000|2.0|||T|N|\n"
        )
        result = self._parse(content)
        self.assertEqual(len(result.meters), 2)
        self.assertEqual(len(result.readings), 2)
        self.assertEqual(result.meters[0].serial_number, "S1")
        self.assertEqual(result.meters[1].serial_number, "S2")


# ---------------------------------------------------------------------------
# Service unit tests
# ---------------------------------------------------------------------------

class UpsertMeterTests(TestCase):

    def test_creates_meter_when_not_exists(self):
        parsed = ParsedMeter(mpan="M1", serial_number="S1", registers=["A"])
        meter = _upsert_meter(parsed)
        self.assertEqual(Meter.objects.count(), 1)
        self.assertEqual(meter.serial_number, "S1")
        self.assertEqual(meter.registers, ["A"])

    def test_returns_existing_meter_without_duplicate(self):
        Meter.objects.create(serial_number="S1", mpan="M1", registers=["A"], created_at=timezone.now())
        parsed = ParsedMeter(mpan="M1", serial_number="S1", registers=["A"])
        _upsert_meter(parsed)
        self.assertEqual(Meter.objects.count(), 1)

    def test_adds_new_registers_to_existing_meter(self):
        Meter.objects.create(serial_number="S1", mpan="M1", registers=["A"], created_at=timezone.now())
        parsed = ParsedMeter(mpan="M1", serial_number="S1", registers=["A", "B"])
        _upsert_meter(parsed)
        meter = Meter.objects.get(serial_number="S1")
        self.assertIn("B", meter.registers)
        self.assertEqual(len(meter.registers), 2)

    def test_does_not_duplicate_existing_registers(self):
        Meter.objects.create(serial_number="S1", mpan="M1", registers=["A"], created_at=timezone.now())
        parsed = ParsedMeter(mpan="M1", serial_number="S1", registers=["A"])
        _upsert_meter(parsed)
        meter = Meter.objects.get(serial_number="S1")
        self.assertEqual(meter.registers, ["A"])


class ImportReadingsServiceTests(TestCase):

    def _make_parse_result(self, serial="SER1", mpan="MPAN1", register="S",
                           dt="20260212000000", reading="100.0") -> ParseResult:
        meter = ParsedMeter(mpan=mpan, serial_number=serial, registers=[register])
        r = ParsedReading(
            mpan=mpan,
            serial_number=serial,
            validation_status="V",
            reading_type="D",
            register_id=register,
            reading_datetime=make_aware(datetime.strptime(dt, "%Y%m%d%H%M%S")),
            reading=Decimal(reading),
            md_reset_datetime=None,
            md_reset_count=None,
            reading_flag="V",
            reading_method="N",
            filename="test.uff",
        )
        return ParseResult(meters=[meter], readings=[r])

    def test_creates_meter_and_reading(self):
        result = import_readings(self._make_parse_result())
        self.assertEqual(result.success_count, 1)
        self.assertEqual(result.duplicate_count, 0)
        self.assertEqual(result.error_count, 0)
        self.assertEqual(Meter.objects.count(), 1)
        self.assertEqual(MeterReading.objects.count(), 1)

    def test_counts_duplicates(self):
        parse_result = self._make_parse_result()
        parse_result.readings.append(parse_result.readings[0])
        result = import_readings(parse_result)
        self.assertEqual(result.success_count, 1)
        self.assertEqual(result.duplicate_count, 1)
        self.assertEqual(MeterReading.objects.count(), 1)

    def test_returns_import_result_dataclass(self):
        result = import_readings(self._make_parse_result())
        self.assertIsInstance(result, ImportResult)


# ---------------------------------------------------------------------------
# Integration tests (management command)
# ---------------------------------------------------------------------------

class ImportReadingsCommandTests(TestCase):

    def test_import_creates_meter_and_readings(self):
        test_mpan = "MPAN123"
        test_meter_serial = "METERSERIAL123"
        test_reading = 12345.0

        file_content = f"""
026|{test_mpan}|V|
028|{test_meter_serial}|D|
030|S|20260212000000|{test_reading}|||T|N|
030|A|20260212000000|{test_reading}|||T|N|
"""
        with tempfile.NamedTemporaryFile(mode="w+", delete=False) as f:
            f.write(file_content)
            f.flush()
            call_command("import_readings", f.name)

        self.assertEqual(Meter.objects.count(), 1)
        self.assertEqual(MeterReading.objects.count(), 2)

        meter = Meter.objects.first()
        self.assertEqual(meter.mpan, test_mpan)
        self.assertEqual(meter.serial_number, test_meter_serial)

        reading = MeterReading.objects.first()
        self.assertEqual(reading.mpan, test_mpan)
        self.assertEqual(reading.serial_number, meter)
        self.assertEqual(reading.reading, test_reading)
        self.assertEqual(reading.reading_datetime, make_aware(datetime(2026, 2, 12)))

    def test_dont_import_duplicate_readings(self):
        file_content = """
026|MPAN123|V|
028|METERSERIAL123|D|
030|S|20260212000000|54321.0|||T|N|
030|S|20260212000000|54321.0|||T|N|
"""
        with tempfile.NamedTemporaryFile(mode="w+", delete=False) as f:
            f.write(file_content)
            f.flush()
            call_command("import_readings", f.name)

        self.assertEqual(Meter.objects.count(), 1)
        self.assertEqual(MeterReading.objects.count(), 1)

    def test_file_doesnt_exist(self):
        with self.assertRaises(CommandError):
            call_command("import_readings", "non-existent-file.txt")
