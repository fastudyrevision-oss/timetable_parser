import re
import json

DAYS = ["Monday","Tuesday","Wednesday","Thursday","Friday"]

TIME_PATTERN = r"\d{1,2}:\d{2}\s*(?:AM|PM)\s*-\s*\d{1,2}:\d{2}\s*(?:AM|PM)"
COURSE_PATTERN = r"#([A-Z]+-\d+)"

def normalize_text(text):

    for day in DAYS:
        text = re.sub(fr"{day}(\d)", fr"{day} \1", text)

    text = re.sub(r"\n(AM|PM)", r" \1", text)

    # fix missing spaces like ShahPharmacy
    text = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)

    text = re.sub(r"\s+", " ", text)

    return text


def split_schedules(text):

    parts = re.split(r"Schedule for:", text)

    schedules = []

    for p in parts[1:]:
        program = p.split("DayTime")[0].strip()
        schedules.append((program, p))

    return schedules


def state_machine_parse(block):

    rows = []

    day = None
    time = None
    subject = None
    code = None
    details = ""

    tokens = block.split()

    i = 0

    while i < len(tokens):

        token = tokens[i]

        # Detect day
        if token in DAYS:
            if day and time and subject:
                rows.append({
                    "day": day,
                    "time": time,
                    "subject": subject,
                    "course_code": code,
                    "details": details.strip()
                })

                subject = None
                code = None
                details = ""

            day = token

        # Detect time
        possible_time = " ".join(tokens[i:i+5])

        time_match = re.search(TIME_PATTERN, possible_time)

        if time_match:
            time = time_match.group()
            i += len(time.split()) - 1

        # Detect course code
        if re.match(COURSE_PATTERN, token):

            code = token.replace("#","")

            if subject is None:
                subject = ""

        # Build subject
        elif code is None and time is not None and token not in DAYS:

            if subject is None:
                subject = token
            else:
                subject += " " + token

        # Collect details
        elif code is not None:
            details += " " + token

        i += 1

    if day and time and subject:
        rows.append({
            "day": day,
            "time": time,
            "subject": subject.strip(),
            "course_code": code,
            "details": details.strip()
        })

    return rows


def parse_schedule(text):

    text = normalize_text(text)

    schedules = split_schedules(text)

    result = []

    for program, block in schedules:

        classes = state_machine_parse(block)

        result.append({
            "program": program,
            "classes": classes
        })

    return result


if __name__ == "__main__":

    with open("schedule.txt","r",encoding="utf8") as f:
        text = f.read()

    data = parse_schedule(text)

    with open("parsed_schedule_v3.json","w",encoding="utf8") as f:
        json.dump(data,f,indent=4)

    print("Parsing complete.")