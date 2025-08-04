from django.contrib import admin
from .models import Imam, Badal, Imam_Schedule, KhutbahSchedule

# Register your models here.
admin.site.register(Imam)
admin.site.register(Badal)
admin.site.register(Imam_Schedule)
admin.site.register(KhutbahSchedule)