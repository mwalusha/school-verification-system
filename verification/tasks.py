from celery import shared_task

@shared_task(bind=True)
def process_file(self, file_path, uploaded_by_id):
    import os
    from django.contrib.auth import get_user_model
    User = get_user_model()
    uploaded_by = User.objects.get(id=uploaded_by_id)
    file_name = os.path.basename(file_path)
    errors = []

    log = ImportLog.objects.create(file_name=file_name, uploaded_by=uploaded_by, status='processing')

    try:
        df = pd.read_excel(file_path) if file_name.endswith(('.xls','.xlsx')) else pd.read_csv(file_path)
        df = normalize_headers(df)
        rows = df.to_dict(orient='records')
        total = len(rows)
        failed = 0

        institutions_cache = {i.UIC: i for i in Institution.objects.all()}

        students_batch = []
        for idx, row in enumerate(rows, start=2):
            try:
                inst_name = clean(row.get("institution_name"))
                uic = clean(row.get("uic"))
                knec = clean(row.get("knec_code"))

                if not inst_name or not (uic or knec):
                    raise ValueError("Missing institution identifiers")

                institution = institutions_cache.get(uic)
                if not institution:
                    institution = Institution.objects.create(
                        institution_name=inst_name,
                        UIC=uic,
                        knec_code=knec
                    )
                    if uic:
                        institutions_cache[uic] = institution

                student = Student(
                    institution=institution,
                    full_name=clean(row.get("full_name")),
                    first_name=clean(row.get("first_name")),
                    other_names=clean(row.get("other_names")),
                    surname=clean(row.get("surname")),
                    upi=clean(row.get("upi")),
                    assessment_number=clean(row.get("assessment_number")),
                    gender=clean(row.get("gender")),
                    date_of_birth=safe_parse_date(row.get("date_of_birth")),
                    birth_entry_number=clean(row.get("birth_entry_number")),
                    disability=True if clean(row.get("disability")) else False,
                    grade=clean(row.get("grade"))
                )
                students_batch.append(student)

                if len(students_batch) >= BATCH_SIZE:
                    Student.objects.bulk_create(students_batch)
                    students_batch = []

            except Exception as e:
                failed += 1
                errors.append(f"Row {idx}: {str(e)}")

            # Update progress
            log.progress = idx - 1
            log.save(update_fields=['progress'])

        if students_batch:
            Student.objects.bulk_create(students_batch)

        log.total_records = total
        log.failed_records = failed
        log.success_records = total - failed
        log.failure_messages = "\n".join(errors)
        log.status = 'completed'
        log.save()
        return {"status": "success", "file": file_name}

    except Exception as e:
        log.status = 'failed'
        log.failure_messages = str(e)
        log.save()
        return {"status": "error", "file": file_name, "error": str(e)}


from celery import shared_task
from django.db import transaction
from .models import Institution, Student, ImportLog

@shared_task(bind=True)
def import_students_task(self, rows, user_id):
    log = ImportLog.objects.create(
        file_name="Background Import",
        uploaded_by_id=user_id,
        status="processing"
    )

    success = 0
    failed = 0

    with transaction.atomic():
        for row in rows:
            try:
                # reuse SAME logic from upload_students
                # create institution + student
                success += 1
            except Exception as e:
                failed += 1

            self.update_state(
                state="PROGRESS",
                meta={"current": success + failed}
            )

    log.success_records = success
    log.failed_records = failed
    log.status = "completed"
    log.save()
