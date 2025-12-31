import json
from django.shortcuts import render
from django.db import transaction
from django.contrib.auth.decorators import login_required
from .forms import MultiFileUploadForm
from .models import User, Institution, Student, ImportLog
import pandas as pd
from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Count
from django.http import HttpResponse
import csv
BATCH_SIZE = 1000

# -------------------- Utility Functions --------------------

def normalize_headers(df):
    df.columns = [
        str(c).strip().lower().replace(" ", "_").replace(".", "_")
        for c in df.columns
    ]
    return df

def clean(value):
    if value is None or pd.isna(value):
        return None
    value = str(value).strip()
    return value if value not in ["", "na", "nan", "-", "0"] else None

def safe_parse_date(value):
    if value is None or pd.isna(value):
        return None
    dt = pd.to_datetime(value, errors="coerce")
    return None if pd.isna(dt) else dt.date()

def parse_bool(value):
    if value is None or pd.isna(value):
        return None
    return str(value).strip().lower() in ["yes", "true", "1"]

def normalize_school_type(value):
    if not value:
        return None
    v = str(value).lower()
    if "public" in v:
        return "public"
    if "private" in v:
        return "private"
    return None

def normalize_school_level(value):
    if not value:
        return None
    v = str(value).lower()
    if "primary" in v:
        return "primary"
    if "junior" in v or "jss" in v:
        return "junior_secondary"
    if "secondary" in v:
        return "secondary"
    return None

# -------------------- Upload View --------------------

@login_required
def upload_students_and_institutions(request):
    form = MultiFileUploadForm()
    errors = []
    success = False

    if request.method == "POST":
        form = MultiFileUploadForm(request.POST, request.FILES)
        if form.is_valid():
            files = request.FILES.getlist("files")

            for f in files:
                failed = 0
                messages = []
                failed_rows_data = []

                try:
                    # Detect file type
                    is_excel = f.name.endswith((".xls", ".xlsx"))

                    if not is_excel:
                        chunk_size = 1000
                        reader = pd.read_csv(f, dtype=str, chunksize=chunk_size)
                    else:
                        reader = [pd.read_excel(f, dtype=str)]

                    # Cache existing Institutions & Students
                    institutions_by_uic = {i.UIC.lower(): i for i in Institution.objects.exclude(UIC__isnull=True)}
                    institutions_by_knec = {i.knec_code.lower(): i for i in Institution.objects.exclude(knec_code__isnull=True)}
                    existing_upi = set(Student.objects.exclude(upi__isnull=True).values_list("upi", flat=True))
                    existing_assessment = set(Student.objects.exclude(assessment_number__isnull=True).values_list("assessment_number", flat=True))

                    for chunk in reader:
                        chunk = normalize_headers(chunk)
                        header_map = {"subcounty": "sub_county", "leves": "leves"}
                        chunk.rename(columns=header_map, inplace=True)

                        rows = chunk.to_dict(orient="records")
                        total = len(rows)

                        prepared_institutions = {}
                        prepared_students = []

                        for idx, row in enumerate(rows, start=2):
                            try:
                                # ---------------- Institutions ----------------
                                uic = clean(row.get("uic"))
                                knec = clean(row.get("knec_code"))
                                if not (uic or knec):
                                    raise ValueError("Missing UIC or KNEC code")
                                inst_key = uic or knec

                                # HOI info
                                hoi_name = clean(row.get("hoi_full_name"))
                                hoi_tsc = clean(row.get("hoi_tsc_no"))
                                hoi_phone = clean(row.get("hoi_mobile_no"))

                                hoi_user = None
                                if hoi_tsc:
                                    hoi_user, _ = User.objects.get_or_create(
                                        tsc_number=hoi_tsc,
                                        defaults={
                                            "full_name": hoi_name,
                                            "phone_number": hoi_phone,
                                            "user_role": "principal",
                                            "active": True,
                                        }
                                    )

                                # Find existing Institution
                                institution = (
                                    institutions_by_uic.get(uic.lower()) if uic else None
                                ) or (
                                    institutions_by_knec.get(knec.lower()) if knec else None
                                )

                                if not institution:
                                    if inst_key not in prepared_institutions:
                                        prepared_institutions[inst_key] = Institution(
                                            institution_name=clean(row.get("name_of_institution")) or "Unknown Institution",
                                            UIC=uic,
                                            knec_code=knec,
                                            region=clean(row.get("region")),
                                            county=clean(row.get("county")),
                                            sub_county=clean(row.get("sub_county")),
                                            division=clean(row.get("division")),
                                            zone=clean(row.get("zone")),
                                            school_type=normalize_school_type(row.get("institution_type")),
                                            school_level=normalize_school_level(row.get("leves")),
                                            user=hoi_user,
                                        )
                                    institution = prepared_institutions[inst_key]
                                else:
                                    # Update missing fields
                                    updated = False
                                    for field, value in {
                                        "region": clean(row.get("region")),
                                        "county": clean(row.get("county")),
                                        "sub_county": clean(row.get("sub_county")),
                                        "division": clean(row.get("division")),
                                        "zone": clean(row.get("zone")),
                                        "school_type": normalize_school_type(row.get("institution_type")),
                                        "school_level": normalize_school_level(row.get("leves")),
                                    }.items():
                                        if value and not getattr(institution, field):
                                            setattr(institution, field, value)
                                            updated = True
                                    if hoi_user and institution.user is None:
                                        institution.user = hoi_user
                                        updated = True
                                    if updated:
                                        institution.save()

                                # ---------------- Students ----------------
                                upi = clean(row.get("upi"))
                                assessment = clean(row.get("assessment_number"))

                                if (upi and upi not in existing_upi) or (assessment and assessment not in existing_assessment):
                                    student = Student(
                                        institution=institution,
                                        full_name=clean(row.get("full_name")),
                                        first_name=clean(row.get("first_name")),
                                        other_names=clean(row.get("other_names")),
                                        surname=clean(row.get("surname")),
                                        upi=upi,
                                        assessment_number=assessment,
                                        gender=clean(row.get("gender")),
                                        date_of_birth=safe_parse_date(row.get("date_of_birth")),
                                        birth_entry_number=clean(row.get("birth_entry_number")),
                                        disability=parse_bool(row.get("disability")),
                                        grade=clean(row.get("grade")),
                                    )
                                    prepared_students.append(student)
                                    if upi:
                                        existing_upi.add(upi)
                                    if assessment:
                                        existing_assessment.add(assessment)

                            except Exception as row_error:
                                failed += 1
                                messages.append(f"Row {idx}: {row_error}")
                                failed_rows_data.append(row)  # Store the row for editing later

                        # ---------------- Save in batches ----------------
                        with transaction.atomic():
                            Institution.objects.bulk_create(prepared_institutions.values(), ignore_conflicts=True)

                            # Refresh FK cache
                            institutions_by_uic.update({i.UIC.lower(): i for i in Institution.objects.exclude(UIC__isnull=True)})
                            institutions_by_knec.update({i.knec_code.lower(): i for i in Institution.objects.exclude(knec_code__isnull=True)})

                            # Assign FK for students
                            for s in prepared_students:
                                if s.institution.pk is None:
                                    s.institution = (
                                        institutions_by_uic.get(s.institution.UIC.lower())
                                        if s.institution.UIC
                                        else institutions_by_knec.get(s.institution.knec_code.lower())
                                    )

                            # Bulk insert students
                            for i in range(0, len(prepared_students), BATCH_SIZE):
                                Student.objects.bulk_create(prepared_students[i:i+BATCH_SIZE], ignore_conflicts=True)

                        # Log per chunk
                        ImportLog.objects.create(
                            file_name=f.name,
                            total_records=total,
                            failed_records=failed,
                            success_records=total - failed,
                            failure_messages="\n".join(messages),
                            failed_data=json.dumps(failed_rows_data),
                            uploaded_by=request.user,
                            status="completed",
                        )
                        success = True

                except Exception as file_error:
                    errors.append((f.name, str(file_error)))

    return render(request, "upload.html", {"form": form, "errors": errors, "success": success})


# =====================================================
# Dashboard
# =====================================================


from django.db.models import Count
from django.contrib.auth.decorators import login_required
from .models import Student, Institution

@login_required
def dashboard(request):
    context = {
        # ---------------- STUDENTS ----------------
        "by_county": Institution.objects
            .values("county")
            .annotate(total=Count("student"))
            .order_by("-total"),

        "by_level": Institution.objects
            .values("school_level")
            .annotate(total=Count("student"))
            .order_by("-total"),

        "by_type": Institution.objects
            .values("school_type")
            .annotate(total=Count("student"))
            .order_by("-total"),

        "gender_split": Student.objects
            .values("gender")
            .annotate(total=Count("id"))
            .order_by("-total"),

        # ---------------- SCHOOLS ----------------
        "total_schools": Institution.objects.count(),

        "schools_by_county": Institution.objects
            .values("county")
            .annotate(total=Count("id"))
            .order_by("-total"),

        "schools_by_level": Institution.objects
            .values("school_level")
            .annotate(total=Count("id"))
            .order_by("-total"),

        "schools_by_type": Institution.objects
            .values("school_type")
            .annotate(total=Count("id"))
            .order_by("-total"),

        "students_per_school": Institution.objects
            .annotate(total_students=Count("student"))
            .order_by("-total_students"),
    }

    return render(request, "dashboard.html", context)



# =====================================================
# Export Helpers & Views
# =====================================================




# =====================================================
# EXPORTS
# =====================================================

def export_csv(filename, headers, rows):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    writer = csv.writer(response)
    writer.writerow(headers)
    writer.writerows(rows)
    return response


@login_required
def export_all_students(request):
    students = Student.objects.select_related("institution")
    rows = [[
        s.full_name, s.upi, s.assessment_number, s.gender, s.grade,
        s.institution.institution_name if s.institution else "",
        s.institution.county if s.institution else "",
        s.institution.school_level if s.institution else "",
        s.institution.school_type if s.institution else ""
    ] for s in students]

    return export_csv(
        "all_students.csv",
        ["Name", "UPI", "Assessment", "Gender", "Grade", "School", "County", "Level", "Type"],
        rows
    )


@login_required
def export_by_county(request):
    data = Institution.objects.values("county").annotate(total=Count("student"))
    return export_csv("students_by_county.csv", ["County", "Total"], [(d["county"], d["total"]) for d in data])


@login_required
def export_by_level(request):
    data = Institution.objects.values("school_level").annotate(total=Count("student"))
    return export_csv("students_by_level.csv", ["Level", "Total"], [(d["school_level"], d["total"]) for d in data])


@login_required
def export_by_type(request):
    data = Institution.objects.values("school_type").annotate(total=Count("student"))
    return export_csv("students_by_type.csv", ["Type", "Total"], [(d["school_type"], d["total"]) for d in data])


@login_required
def export_by_gender(request):
    data = Student.objects.values("gender").annotate(total=Count("id"))
    return export_csv("students_by_gender.csv", ["Gender", "Total"], [(d["gender"], d["total"]) for d in data])




# =====================================================
# IMPORT STATUS
# =====================================================

@login_required
def import_status(request):
    logs = ImportLog.objects.filter(uploaded_by=request.user).order_by('-created_at')
    
    # Add progress_percent to each log
    for log in logs:
        try:
            log.progress_percent = int((log.success_records / log.total_records) * 100)
        except:
            log.progress_percent = 0

    return render(request, "import_status.html", {"logs": logs})


@login_required
def delete_import_log(request, log_id):
    log = get_object_or_404(ImportLog, id=log_id, uploaded_by=request.user)
    log.delete()
    return redirect('import_status')
from django.contrib import messages
from django.shortcuts import redirect

@login_required
def delete_selected_import_logs(request):
    if request.method == "POST":
        selected_ids = request.POST.getlist("selected_logs")
        if selected_ids:
            ImportLog.objects.filter(id__in=selected_ids, uploaded_by=request.user).delete()
            messages.success(request, f"{len(selected_ids)} log(s) deleted successfully.")
        else:
            messages.warning(request, "No logs were selected.")
    return redirect("import_status")

@login_required
def edit_failed_log(request, log_id):
    import json
    log = get_object_or_404(ImportLog, id=log_id, uploaded_by=request.user)

    try:
        failed_rows = json.loads(log.failed_data)  # List of dicts
    except:
        failed_rows = []

    if request.method == "POST":
        row_index = int(request.POST.get("row_index"))
        row_data = {k: request.POST.get(k) for k in failed_rows[row_index].keys()}

        # ------------------ Re-upload logic ------------------
        try:
            # ---------------- Institutions ----------------
            uic = clean(row_data.get("uic"))
            knec = clean(row_data.get("knec_code"))
            if not (uic or knec):
                raise ValueError("Missing UIC or KNEC code")
            inst_key = uic or knec

            # HOI info
            hoi_name = clean(row_data.get("hoi_full_name"))
            hoi_tsc = clean(row_data.get("hoi_tsc_no"))
            hoi_phone = clean(row_data.get("hoi_mobile_no"))

            hoi_user = None
            if hoi_tsc:
                hoi_user, _ = User.objects.get_or_create(
                    tsc_number=hoi_tsc,
                    defaults={
                        "full_name": hoi_name,
                        "phone_number": hoi_phone,
                        "user_role": "principal",
                        "active": True,
                    }
                )

            # Find existing Institution
            institution = None
            if uic:
                institution = Institution.objects.filter(UIC__iexact=uic).first()
            if not institution and knec:
                institution = Institution.objects.filter(knec_code__iexact=knec).first()

            if not institution:
                institution = Institution.objects.create(
                    institution_name=clean(row_data.get("name_of_institution")) or "Unknown Institution",
                    UIC=uic,
                    knec_code=knec,
                    region=clean(row_data.get("region")),
                    county=clean(row_data.get("county")),
                    sub_county=clean(row_data.get("sub_county")),
                    division=clean(row_data.get("division")),
                    zone=clean(row_data.get("zone")),
                    school_type=normalize_school_type(row_data.get("institution_type")),
                    school_level=normalize_school_level(row_data.get("leves")),
                    user=hoi_user,
                )
            else:
                # Update missing fields
                updated = False
                for field, value in {
                    "region": clean(row_data.get("region")),
                    "county": clean(row_data.get("county")),
                    "sub_county": clean(row_data.get("sub_county")),
                    "division": clean(row_data.get("division")),
                    "zone": clean(row_data.get("zone")),
                    "school_type": normalize_school_type(row_data.get("institution_type")),
                    "school_level": normalize_school_level(row_data.get("leves")),
                }.items():
                    if value and not getattr(institution, field):
                        setattr(institution, field, value)
                        updated = True
                if hoi_user and institution.user is None:
                    institution.user = hoi_user
                    updated = True
                if updated:
                    institution.save()

            # ---------------- Students ----------------
            upi = clean(row_data.get("upi"))
            assessment = clean(row_data.get("assessment_number"))

            student_exists = Student.objects.filter(
                upi__iexact=upi
            ).exists() if upi else False

            if not student_exists:
                Student.objects.create(
                    institution=institution,
                    full_name=clean(row_data.get("full_name")),
                    first_name=clean(row_data.get("first_name")),
                    other_names=clean(row_data.get("other_names")),
                    surname=clean(row_data.get("surname")),
                    upi=upi,
                    assessment_number=assessment,
                    gender=clean(row_data.get("gender")),
                    date_of_birth=safe_parse_date(row_data.get("date_of_birth")),
                    birth_entry_number=clean(row_data.get("birth_entry_number")),
                    disability=parse_bool(row_data.get("disability")),
                    grade=clean(row_data.get("grade")),
                )

            # Success message
            from django.contrib import messages
            messages.success(request, "Row re-uploaded successfully.")
            return redirect("import_status")

        except Exception as e:
            messages.error(request, f"Failed to re-upload row: {e}")

    return render(request, "edit_failed_log.html", {
        "log": log,
        "failed_rows": failed_rows,
    })

@login_required
def export_schools_by_county(request):
    rows = Institution.objects.values("county").annotate(total=Count("id"))
    return export_csv(
        "schools_by_county.csv",
        ["County", "Total Schools"],
        [(r["county"], r["total"]) for r in rows]
    )


@login_required
def export_schools_by_level(request):
    rows = Institution.objects.values("school_level").annotate(total=Count("id"))
    return export_csv(
        "schools_by_level.csv",
        ["School Level", "Total Schools"],
        [(r["school_level"], r["total"]) for r in rows]
    )


@login_required
def export_schools_by_type(request):
    rows = Institution.objects.values("school_type").annotate(total=Count("id"))
    return export_csv(
        "schools_by_type.csv",
        ["School Type", "Total Schools"],
        [(r["school_type"], r["total"]) for r in rows]
    )


@login_required
def export_students_per_school(request):
    rows = Institution.objects.annotate(total_students=Count("student"))
    return export_csv(
        "students_per_school.csv",
        ["Institution", "Total Students"],
        [(r.institution_name, r.total_students) for r in rows]
    )
