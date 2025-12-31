import pandas as pd
import re

HEADER_MAP = {
    # Institution
    "institution name": "institution_name",
    "school name": "institution_name",

    "uic": "UIC",
    "u.i.c": "UIC",
    "school uic": "UIC",

    "knec": "knec_code",
    "knec code": "knec_code",
    "center code": "knec_code",

    # Student
    "full name": "full_name",
    "surname": "surname",
    "first name": "first_name",
    "other names": "other_names",

    "upi": "upi",
    "assessment number": "assessment_number",
    "assesment number": "assessment_number",  # common typo

    "gender": "gender",
    "date of birth": "date_of_birth",
    "birth entry number": "birth_entry_number",
    "disability": "disability",
    "grade": "grade",
}


def normalize_headers(df: pd.DataFrame) -> pd.DataFrame:
    new_columns = {}

    for col in df.columns:
        clean_col = (
            str(col)
            .lower()
            .replace("\n", " ")
            .replace("_", " ")
            .strip()
        )

        clean_col = re.sub(r"\s+", " ", clean_col)

        mapped = HEADER_MAP.get(clean_col)
        new_columns[col] = mapped if mapped else clean_col.replace(" ", "_")

    df.rename(columns=new_columns, inplace=True)
    return df


def clean(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    return str(value).strip()


def safe_parse_date(value):
    try:
        return pd.to_datetime(value, errors="coerce").date()
    except Exception:
        return None


