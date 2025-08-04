from django.db import models
from django.utils import timezone
from datetime import date
from django.contrib.auth.models import User

# Create your models here.

# Imam profile
class Imam(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)
    imam_name = models.TextField(max_length=50)
    imam_birthdate = models.DateField(null=True, blank=True)
    imam_email = models.EmailField(max_length=50)
    imam_nophone = models.CharField(max_length=20)
    imam_address = models.TextField(max_length=50)
    education = models.TextField(max_length=100)
    service_start_date = models.DateField(null=True, blank=True)
    yos = models.IntegerField(default=0)
    imam_image = models.ImageField(upload_to='imam_images/', blank=True, null=True)

# Badal profile
class Badal(models.Model):
    badal_name = models.TextField(max_length=50)
    badal_birthdate = models.DateField(null=True, blank=True)
    badal_email = models.EmailField(max_length=50)
    badal_nophone = models.CharField(max_length=20)
    badal_address = models.TextField(max_length=50)

# Prayer time choices shared across models
PRAYER_TIMES = [
    ('Subuh', 'Subuh'), 
    ('Zohor', 'Zohor'), 
    ('Asar', 'Asar'), 
    ('Maghrib', 'Maghrib'), 
    ('Isyak', 'Isyak')
    ]

# Imam Schedule
class Imam_Schedule(models.Model):
    date = models.DateField()
    prayer_time = models.CharField(choices=PRAYER_TIMES, max_length=10)
    imam = models.ForeignKey('Imam', on_delete=models.SET_NULL, null=True, related_name='imam')
    badal = models.ForeignKey('Badal', on_delete=models.SET_NULL, null=True, related_name='badal')
    is_published = models.BooleanField(default=False)

    class Meta:
        unique_together = ('date', 'prayer_time')

# Khutbah schedule
class KhutbahSchedule(models.Model):
    date = models.DateField()
    topic = models.CharField(max_length=200)
    khatib = models.ForeignKey('Imam', on_delete=models.CASCADE)
    script_file = models.FileField(upload_to='khutbah_scripts/', blank=True, null=True) 

# Attendance
class Attendance(models.Model):
    schedule = models.ForeignKey(Imam_Schedule, on_delete=models.CASCADE)
    imam = models.ForeignKey(Imam, on_delete=models.CASCADE)
    date = models.DateField(null=True, blank=True) 
    attend_time = models.DateTimeField(auto_now_add=True)

STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('accepted', 'Accepted'),
        ('declined', 'Declined'),
    ]

# Replacement Request
class ReplacementRequest(models.Model):
    imam = models.ForeignKey(Imam, on_delete=models.CASCADE, related_name='replacement_requests')
    date = models.DateField()  
    reason = models.TextField() 
    prayer_time = models.CharField(choices=PRAYER_TIMES, max_length=10)  
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    accepted_by = models.ForeignKey(Imam, null=True, blank=True, on_delete=models.SET_NULL, related_name='accepted_replacements')
    created_at = models.DateTimeField(auto_now_add=True)
    declined_by = models.ManyToManyField(Imam, related_name='declined_replacements', blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.imam.imam_name} - {self.date} ({self.prayer_time})"

class SwapRequest(models.Model):
    requester = models.ForeignKey(Imam, on_delete=models.CASCADE, related_name='my_swap_requests')
    target_imam = models.ForeignKey(Imam, on_delete=models.CASCADE, related_name='incoming_swap_requests')
    requester_date = models.DateField(default=date.today)
    requester_prayer_time = models.CharField(max_length=10, choices=PRAYER_TIMES)
    target_date = models.DateField(default=date.today)
    target_prayer_time = models.CharField(max_length=10, choices=PRAYER_TIMES, default=date.today)
    reason = models.TextField()
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)