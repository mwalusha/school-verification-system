from django.contrib import admin
from .models import User, Institution, Student

# ------------------- User Admin -------------------
@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'tsc_number', 'phone_number', 'user_role', 'active')
    search_fields = ('full_name', 'tsc_number', 'phone_number', 'knec_code', 'UIC')
    list_filter = ('user_role', 'active')


# ------------------- Student Inline -------------------
class StudentInline(admin.TabularInline):
    model = Student
    extra = 0
    readonly_fields = ('full_name', 'gender', 'grade', 'upi', 'assessment_number')
    show_change_link = True


# ------------------- Institution Admin -------------------
from django.utils.html import format_html
from django.urls import reverse

@admin.register(Institution)
class InstitutionAdmin(admin.ModelAdmin):
    list_display = (
        'institution_name', 'region', 'county', 'sub_county', 
        'school_type', 'school_level', 'hoi_info'
    )
    search_fields = (
        'institution_name', 'region', 'county', 'sub_county', 
        'user__full_name', 'UIC', 'knec_code'
    )
    list_filter = ('region', 'county', 'school_type', 'school_level')
    inlines = [StudentInline]

    # Combined HOI info column
    def hoi_info(self, obj):
        if obj.user:
            # Link to HOI user admin page
            url = reverse("admin:verification_user_change", args=[obj.user.id])

            return format_html(
                '<a href="{}">{}</a> (UIC: {} | KNEC: {})',
                url,
                obj.user.full_name,
                obj.user.UIC or "-",
                obj.user.knec_code or "-"
            )
        return "-"
    hoi_info.short_description = "Head of Institution"
    hoi_info.admin_order_field = 'user__full_name'



# ------------------- Student Admin -------------------
@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ('full_name', 'institution_name', 'assessment_number', 'upi', 'gender', 'grade')
    search_fields = ('full_name', 'upi', 'assessment_number', 'institution__institution_name')
    list_filter = ('gender', 'grade', 'disability')

    def institution_name(self, obj):
        return obj.institution.institution_name if obj.institution else "-"




