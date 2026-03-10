from django import forms
from django.core.files.uploadedfile import UploadedFile

from meters.parsers import parse_flow_file
from meters.services import ImportResult, import_readings


class UploadForm(forms.Form):
    file = forms.FileField()

    def handle(self, file: UploadedFile) -> ImportResult:
        lines = file.read().decode("utf-8").splitlines()
        parse_result = parse_flow_file(lines, filename=file.name)
        return import_readings(parse_result)
