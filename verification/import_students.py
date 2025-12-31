import pandas as pd
import re

from verification.models import Student, Institution

# --------------------------
# Step 1: Load Excel file
# --------------------------
df = pd.read_excel('UIC.xlsx')  # <-- Replace with your file path if different

# --------------------------
# Step 2: Clean column headers
# --------------------------
def clean_header(col):
    col = col.replace('\n', ' ')       # remove line breaks
    col = col.strip()                  # remove leading/trailing spaces
    col = col.lower()                  # lowercase
    col = re.sub(r'[^a-z0-9 ]', '', col)  # remove symbols
    col = re.sub(r'\s+', '_', col)    # spaces → underscore
    return col

df.columns = [clean_header(c) for c in df.columns]

# --------------------------
# Step 3: Preview cleaned headers and data
# --------------------------
print("CLEANED HEADERS:")
print(df.columns.tolist())

print("DATA PREVIEW:")
print(df.head())

# --------------------------
# Step 4: Create full name
# --------------------------
df['full_name'] = (
    df['surname'].fillna('') + ' ' +
    df['first_name'].fillna('') + ' ' +
    df['other_names'].fillna('')
).str.strip()

# --------------------------
# Step 5: Convert date_of_birth safely
# --------------------------
df['date_of_birth'] = pd.to_datetime(df['date_of_birth'], errors='coerce')

# Convert NaT → None, valid dates → Python datetime.date
df['date_of_birth'] = df['date_of_birth'].apply(
    lambda x: x.date() if pd.notnull(x) else None
)

# Preview full_name and date_of_birth
print(df[['full_name', 'date_of_birth']].head(10))

# --------------------------
# Step 6: Save to database
# --------------------------
institution = Institution.objects.first()  # Use first institution as default

for _, row in df.iterrows():
    Student.objects.create(
        institution=institution,
        upi=row['upi'],
        UIC=row['uic'],
        assessment_number=row['assesment_number'],
        full_name=row['full_name'],
        gender=row['gender'],
        date_of_birth=row['date_of_birth'],  # NULLs allowed
        birth_entry_number=row['birth_entry_number'],
        grade=row['grade'],
    )

print("✅ All students have been saved successfully.")


