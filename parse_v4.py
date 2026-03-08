import pdfplumber
import json
import re

def extract_program(text):
    """
    Extract program name from section header.
    Example:
    Schedule for: BS in Cyber Security Regular 0 (2025-2029) Semester#2
    """
    match = re.search(r"Schedule for:(.*)", text)
    return match.group(1).strip() if match else "Unknown Program"


def parse_subject(subject_raw):
    """
    Extract subject name and course code from subject column.
    Example:
    'Object Oriented Programming #CMPC-5202'
    -> subject: Object Oriented Programming
       course_code: CMPC-5202
    """
    if not subject_raw:
        return "", ""

    match = re.search(r"#([A-Z]+-\d+)", subject_raw)
    course_code = match.group(1) if match else ""

    subject = subject_raw.split("#")[0].strip()

    return subject, course_code


def extract_tables_from_pdf(pdf_path):
    """
    Extract timetable rows from PDF using pdfplumber tables.
    Returns structured list of schedule entries.
    """
    data = []

    with pdfplumber.open(pdf_path) as pdf:

        for page in pdf.pages:

            text = page.extract_text() or ""

            program = extract_program(text)

            tables = page.extract_tables()

            for table in tables:

                # skip header row if exists
                rows = table[1:] if table and table[0] else table

                for row in rows:

                    if not row or len(row) < 5:
                        continue

                    day = row[0]
                    time = row[1]
                    subject_raw = row[2]
                    teacher = row[3]
                    room = row[4]

                    subject, course_code = parse_subject(subject_raw)

                    data.append({
                        "program": program,
                        "day": day,
                        "time": time,
                        "subject": subject,
                        "course_code": course_code,
                        "teacher": teacher,
                        "room": room
                    })

    return data


def main():

    pdf_path = "schedule.pdf"

    print("Extracting tables...")

    schedule = extract_tables_from_pdf(pdf_path)

    with open("parsed_schedule_v4.json", "w", encoding="utf-8") as f:
        json.dump(schedule, f, indent=4)

    print(f"Extraction complete. Rows: {len(schedule)}")


if __name__ == "__main__":
    main()