from django.db import models
from django.db.models import Q
from django.conf import settings



# -------------------- User --------------------
class User(models.Model):
    knec_code = models.CharField(max_length=255, unique=True, null=True, blank=True)
    UIC = models.CharField(max_length=255, unique=True, null=True, blank=True)
    password = models.CharField(max_length=255)
    user_role = models.CharField(max_length=50, null=True, blank=True)
    full_name = models.CharField(max_length=300, null=True, blank=True)
    phone_number = models.CharField(max_length=300, null=True, blank=True)
    tsc_number = models.CharField(max_length=300, null=True, blank=True)
    active = models.BooleanField(default=True)
    password_updated = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.full_name or self.knec_code or self.UIC or f"User #{self.id}"

# -------------------- Institution --------------------
class Institution(models.Model):
    institution_name = models.CharField(max_length=500)
    UIC = models.CharField(max_length=255, unique=True, null=True, blank=True)
    knec_code = models.CharField(max_length=255, unique=True, null=True, blank=True)
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='institution_as_hoi'  # avoids clash
    )
    region = models.CharField(max_length=300, null=True, blank=True)
    county = models.CharField(max_length=300, null=True, blank=True)
    sub_county = models.CharField(max_length=300, null=True, blank=True)
    division = models.CharField(max_length=300, null=True, blank=True)
    zone = models.CharField(max_length=300, null=True, blank=True)
    school_type = models.CharField(
        max_length=20,
        choices=[('private', 'Private'), ('public', 'Public')],
        null=True, blank=True
    )
    school_level = models.CharField(
        max_length=30,
        choices=[('primary', 'Primary'), ('junior_secondary', 'Junior Secondary'), ('secondary', 'Secondary')],
        null=True, blank=True
    )

    def __str__(self):
        return self.institution_name



# -------------------- Student --------------------
class Student(models.Model):
    institution = models.ForeignKey(Institution, on_delete=models.SET_NULL, null=True, blank=True)
    upi = models.CharField(max_length=300, null=True, blank=True)
    assessment_number = models.CharField(max_length=300, null=True, blank=True)
    full_name = models.CharField(max_length=300, null=True, blank=True)
    first_name = models.CharField(max_length=150, null=True, blank=True)
    other_names = models.CharField(max_length=150, null=True, blank=True)
    surname = models.CharField(max_length=150, null=True, blank=True)
    gender = models.CharField(max_length=50, null=True, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    birth_entry_number = models.CharField(max_length=300, null=True, blank=True)
    disability = models.BooleanField(null=True)
    grade = models.CharField(max_length=300, null=True, blank=True)
    reason_type = models.CharField(
        max_length=20,
        choices=[('transferred','Transferred'),('deceased','Deceased'),('dropout','Dropout'),('other','Other')],
        null=True, blank=True
    )
    reason = models.TextField(null=True, blank=True)
    reason_document = models.TextField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['upi', 'institution'], name='unique_upi_institution', condition=~Q(upi='') & Q(upi__isnull=False)),
            models.UniqueConstraint(fields=['assessment_number', 'institution'], name='unique_assessment_institution', condition=~Q(assessment_number='') & Q(assessment_number__isnull=False)),
        ]

    def __str__(self):
        return self.full_name or f"Student #{self.id}"

from django.db import models
from django.conf import settings
import json

class ImportLog(models.Model):
    STATUS_CHOICES = [
        ('queued', 'Queued'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]

    file_name = models.CharField(max_length=255)
    total_records = models.PositiveIntegerField(default=0)
    failed_records = models.PositiveIntegerField(default=0)
    success_records = models.PositiveIntegerField(default=0)
    failure_messages = models.TextField(blank=True, null=True)
    failed_data = models.JSONField(blank=True, null=True)  # <-- Add this
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='queued')
    progress = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.file_name} ({self.status})"
