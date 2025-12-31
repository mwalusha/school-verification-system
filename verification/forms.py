from django import forms

class MultiFileUploadForm(forms.Form):
    files = forms.FileField(
        label="Select Files",
        help_text="Upload Excel or CSV files",
        required=True
    )


from django import forms
from .models import Institution

class InstitutionForm(forms.ModelForm):
    class Meta:
        model = Institution
        fields = [
            'institution_name', 'UIC', 'knec_code', 'region', 'county',
            'sub_county', 'division', 'zone', 'school_type', 'school_level', 'user'
        ]

