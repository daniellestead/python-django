from django.db import models
from django.contrib.postgres.fields import ArrayField

class Meter(models.Model):
    serial_number = models.CharField(max_length=64, primary_key=True)
    mpan = models.CharField(max_length=21, unique=True)
    registers = ArrayField(
        models.CharField(max_length=8),
        default=list,
        blank=True,
        null=True
    )
    created_at = models.DateTimeField(auto_created=True)

    def __str__(self) -> str:
        return self.serial_number

class MeterReading(models.Model):

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["serial_number", "register_id", "reading_datetime"],
                name="unique_meter_reading_datetime"
            )
        ]

    class ValidationStatus(models.TextChoices):
        VALIDATED = "V", "Validated"
        FAILED = "F", "Failed"
        NOT_VALIDATED = "U", "Not validated"

    class ReadingType(models.TextChoices):
        A = "A", "Actual change of supplier read"
        C = "C", "Customer own read"
        D = "D", "Deemed"
        F = "F", "Final"
        I = "I", "Initial"
        M = "M", "MAR"
        O = "O", "Old supplier's estimated CoS reading"
        P = "P", "Electronically collected via PPMIP"
        Q = "Q", "Meter reading modified manually by DC"
        R = "R", "Routine"
        S = "S", "Special"
        T = "T", "Proving rest reading"
        U = "U", "Forward migration CoA"
        V = "V", "Forward migration CoS"
        W = "W", "Withdrawn"
        X = "X", "Supplier agreed switch read"
        Y = "Y", "Reverse migration CoS"
        Z = "Z", "Actual change of tenancy read"

    class ReadingFlag(models.TextChoices):
        VALID = "V", "Valid"
        SUSPECT = "F", "Suspect"    

    class ReadingMethod(models.TextChoices):
        NOT_VIEWED = "N", "Not viewed"
        VIEWED = "P", "Viewed"    

    # Fields in the "026 - MPAN Cores" row
    mpan = models.CharField(max_length=21)
    validation_status = models.CharField(max_length=1, choices=ValidationStatus.choices)

    # Fields in the "028 - Meter/Reading Types" row
    serial_number = models.ForeignKey(
        "Meter",
        on_delete=models.CASCADE
    )
    reading_type = models.CharField(max_length=1, choices=ReadingType.choices)

    # Fields in the "030 - Register Readings" row
    register_id = models.CharField(max_length=2)
    reading_datetime = models.DateTimeField()
    reading = models.DecimalField(max_digits=10, decimal_places=1)
    md_reset_datetime = models.DateTimeField(null=True)
    md_reset_count = models.IntegerField(null=True)
    reading_flag = models.CharField(max_length=1, choices=ReadingFlag.choices)
    reading_method = models.CharField(max_length=1, choices=ReadingMethod.choices)

    filename = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_created=True)

    def __str__(self) -> str:
        return f"{self.serial_number} {self.reading} {self.reading_datetime}"
