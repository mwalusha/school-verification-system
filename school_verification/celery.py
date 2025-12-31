import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'school_verification.settings')

app = Celery('school_verification')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()


