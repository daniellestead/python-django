from django.db.models import Q, QuerySet
from django.http import HttpRequest, HttpResponse
from django.shortcuts import render
from django.views import generic

from .forms import UploadForm
from .models import Meter, MeterReading


def meters(request: HttpRequest) -> HttpResponse:
    template_name = "meters/meters.html"
    filter = request.GET.get("filter", "").strip()

    queryset = Meter.objects.order_by("-created_at")

    if filter:
        queryset = queryset.filter(
            Q(serial_number__icontains=filter) |
            Q(mpan__icontains=filter)
        )

    return render(request, template_name, {"meters": queryset, "filter": filter})


class ReadingsView(generic.ListView):
    template_name = "meters/readings.html"
    context_object_name = "readings"

    def get_queryset(self) -> QuerySet[MeterReading]:
        meter_serial = self.kwargs["meter_serial"]
        readings = MeterReading.objects.filter(serial_number=meter_serial)
        return readings.order_by("register_id").order_by("-reading_datetime")


def upload_form(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = UploadForm(request.POST, request.FILES)
        if form.is_valid():
            res = form.handle(request.FILES["file"])

            filename = request.FILES["file"].name
            readings = MeterReading.objects.filter(filename=filename)

            return render(request, "meters/upload_results.html", {
                "results": {
                    "success": res.success_count,
                    "duplicate": res.duplicate_count,
                    "error": res.error_count,
                    "readings": readings,
                }
            })

    form = UploadForm()
    return render(request, "meters/upload_form.html", {"form": form})
