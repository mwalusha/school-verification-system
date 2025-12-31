from django.urls import path
from . import views

urlpatterns = [
    path('upload/', views.upload_students_and_institutions, name='upload_students_and_institutions'),
    path('status/', views.import_status, name='import_status'),
    path('status/delete/<int:log_id>/', views.delete_import_log, name='delete_import_log'),
    path("dashboard/", views.dashboard, name="dashboard"),
    path('delete-selected-logs/', views.delete_selected_import_logs, name='delete_selected_import_logs'),
    path("export/all/", views.export_all_students, name="export_all_students"),
    path("export/county/", views.export_by_county, name="export_by_county"),
    path("export/level/", views.export_by_level, name="export_by_level"),
    path("export/type/", views.export_by_type, name="export_by_type"),
    path("export/gender/", views.export_by_gender, name="export_by_gender"),
    path('edit-failed-log/<int:log_id>/', views.edit_failed_log, name='edit_failed_log'),
    path("export/schools/county/", views.export_schools_by_county, name="export_schools_by_county"),
    path("export/schools/level/", views.export_schools_by_level, name="export_schools_by_level"),
    path("export/schools/type/", views.export_schools_by_type, name="export_schools_by_type"),
    path("export/schools/students/", views.export_students_per_school, name="export_students_per_school"),


]


