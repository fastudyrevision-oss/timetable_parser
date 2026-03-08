import re
import json

DAYS = ["Monday","Tuesday","Wednesday","Thursday","Friday"]

TIME_PATTERN = r"\d{1,2}:\d{2}\s*(?:AM|PM)\s*-\s*\d{1,2}:\d{2}\s*(?:AM|PM)"
COURSE_PATTERN = r"#([A-Z]+-\d+)"

def normalize_text(text):

    # Fix day stuck to time
    for day in DAYS:
        text = re.sub(fr"{day}(\d)", fr"{day} \1", text)

    # Fix AM/PM line breaks
    text = re.sub(r"\n(AM|PM)", r" \1", text)

    # Fix missing space between lowercase and uppercase
    # Example: ShahPharmacy → Shah Pharmacy
    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)

    # Normalize spaces
    text = re.sub(r"\s+", " ", text)

    return text

def split_schedules(text):

    schedules = re.split(r"Schedule for:", text)

    return schedules[1:]


def extract_rows(block):

    pattern = r"(Monday|Tuesday|Wednesday|Thursday|Friday).*?(?=Monday|Tuesday|Wednesday|Thursday|Friday|$)"

    rows = re.findall(pattern, block)

    # re.findall only returns the first group
    rows = re.finditer(pattern, block)

    return [m.group(0) for m in rows]


def parse_row(row):

    day_match = re.search(r"(Monday|Tuesday|Wednesday|Thursday|Friday)", row)
    time_match = re.search(TIME_PATTERN, row)
    course_match = re.search(COURSE_PATTERN, row)

    if not (day_match and time_match and course_match):
        return None

    day = day_match.group()
    time = time_match.group()
    code = course_match.group(1)

    subject_part = row.split(time)[1]
    subject = subject_part.split("#")[0].strip()

    rest = row.split(course_match.group())[1].strip()

    return {
        "day": day,
        "time": time,
        "subject": subject,
        "course_code": code,
        "details": rest
    }


def parse_schedule(text):

    text = normalize_text(text)

    blocks = split_schedules(text)

    result = []

    for block in blocks:

        program = block.split("DayTime")[0].strip()

        rows = extract_rows(block)

        classes = []

        for row in rows:

            parsed = parse_row(row)

            if parsed:
                classes.append(parsed)

        result.append({
            "program": program,
            "classes": classes
        })

    return result


if __name__ == "__main__":

    with open("schedule.txt","r",encoding="utf-8") as f:
        text = f.read()

    data = parse_schedule(text)

    with open("parsed_schedule.json","w",encoding="utf-8") as f:
        json.dump(data,f,indent=4)

    print("Done parsing.")