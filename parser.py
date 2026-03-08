import re
import json

def clean(line):
    return line.strip()

def extract_teacher_room_dept(lines, start_idx):
    """
    Intelligently extract teacher, room, and department from following lines.
    
    Lines can contain:
    - Teacher name (person)
    - Department info (starts with "Department of")
    - Room info (has CR-, Lab, Pharmacy, etc. and locations)
    """
    teacher = ""
    room = ""
    department = ""
    
    extracted_count = 0
    j = start_idx
    
    while j < len(lines) and extracted_count < 10:
        line = clean(lines[j])
        
        # Stop if we hit a day name or time pattern
        if re.match(r'^(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)|\d{1,2}:\d{2}', line):
            break
        
        # Skip empty lines
        if not line or line in ['DayTimeSubject', '(Course Code)TeacherRoom']:
            j += 1
            continue
        
        # Department pattern
        if 'Department of' in line:
            department = line
            extracted_count += 1
        
        # Room pattern (contains CR-, Lab, or location names with parentheses)
        elif re.search(r'(CR-\d+|Lab|Pharmacy|ICS|MAB|IAH|AKM|JBN)', line, re.IGNORECASE):
            room = line
            extracted_count += 1
        
        # Assume it's teacher if not identified as something else and looks like a name
        elif teacher == "" and len(line.split()) <= 4 and 'Department' not in line and 'CR' not in line:
            # Likely a name (1-4 words)
            teacher = line
            extracted_count += 1
        
        j += 1
    
    return teacher, department, room


def extract_header_info(header):
    """
    Extract structured info from header like:
    'BS in Cyber Security Regular 0 ( 2025-2029 ) Semester#2'
    
    Returns: (class_name, support_type, section, batch_years, semester)
    """
    class_name = ""
    support_type = "Regular"
    section = ""
    batch_years = ""
    semester = ""
    
    # Extract batch years (YYYY-YYYY)
    batch_match = re.search(r'\(\s*(\d{4}-\d{4})\s*\)', header)
    if batch_match:
        batch_years = batch_match.group(1)
    
    # Extract semester
    sem_match = re.search(r'Semester#(\d+)', header)
    if sem_match:
        semester = sem_match.group(1)
    
    # Extract support type and section
    # Pattern: "Regular 0" or "Self Support 1"
    support_match = re.search(r'(Regular|Self Support)\s+(\d+)', header)
    if support_match:
        support_type = support_match.group(1)
        section = support_match.group(2)
    
    # Extract class name (BS in ...)
    class_match = re.search(r'(BS in [^(R]+)', header)
    if class_match:
        class_name = class_match.group(1).strip()
    
    return class_name, support_type, section, batch_years, semester


def parse_schedule(text):
    """
    Parse timetable from PDF text with structure:
    Schedule for: [PROGRAM HEADER]
    DayTimeSubject...
    [Classes listed per day]
    """
    programs = []
    
    # Split by "Schedule for:"
    blocks = re.split(r'Schedule for:\s*', text)
    
    for block in blocks:
        block = block.strip()
        if not block or len(block) < 50:  # Skip short blocks
            continue
        
        lines = [clean(l) for l in block.splitlines() if clean(l)]
        
        if not lines:
            continue
        
        # First line is the header with program info
        header = lines[0]
        
        # Extract program details from header
        class_name, support_type, section, batch_years, semester = extract_header_info(header)
        
        schedule = []
        current_day = None
        i = 1
        
        while i < len(lines):
            line = lines[i]
            
            # Check if line starts with a day name
            day_match = re.match(r'^(Monday|Tuesday|Wednesday|Thursday|Friday|Saturday)', line)
            if day_match:
                current_day = day_match.group(1)
            
            # Class pattern: [Time] [Subject] #[CODE] or similar
            # Time format: "8:00 AM - 9:30 AM" or "10:00 AM - 11:00\nAM"
            class_match = re.search(
                r'(\d{1,2}:\d{2}\s*(?:AM|PM)?)\s*[-–]\s*(\d{1,2}:\d{2}\s*(?:AM|PM)?)\s*(.+?)\s*#([A-Z]{2,}-\d+)',
                line
            )
            
            if class_match and current_day:
                start_time = clean(class_match.group(1))
                end_time = clean(class_match.group(2))
                subject = clean(class_match.group(3))
                course_code = clean(class_match.group(4))
                
                # Extract subject from before "(Practical)" if exists
                is_practical = False
                if "(Practical)" in subject or "(practical)" in subject:
                    subject = re.sub(r'\s*\(Practical\)', '', subject, flags=re.IGNORECASE).strip()
                    is_practical = True
                
                # Use improved extraction for teacher, room, department
                teacher, department, room = extract_teacher_room_dept(lines, i + 1)
                
                schedule.append({
                    "day": current_day,
                    "start_time": start_time,
                    "end_time": end_time,
                    "subject": subject,
                    "course_code": course_code,
                    "teacher": teacher,
                    "department": department,
                    "room": room,
                    "practical": is_practical
                })
            
            i += 1
        
        # Only add program if it has classes
        if schedule:
            programs.append({
                "class_name": class_name,
                "support_type": support_type,
                "section": section,
                "semester": semester,
                "batch_years": batch_years,
                "schedule": schedule
            })
    
    return programs


if __name__ == "__main__":
    with open("schedule.txt", "r", encoding="utf-8") as f:
        text = f.read()

    data = parse_schedule(text)

    with open("parsed_schedule.json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

    print(f"Programs parsed: {len(data)}")
    print("\nStructure:")
    for program in data[:3]:  # Show first 3 programs
        print(f"\n  Class: {program['class_name']}")
        print(f"  Support: {program['support_type']}")
        print(f"  Section: {program['section']}")
        print(f"  Semester: {program['semester']}")
        print(f"  Batch: {program['batch_years']}")
        print(f"  Classes: {len(program['schedule'])}")
        if program['schedule']:
            first_class = program['schedule'][0]
            print(f"    Example: {first_class['day']} {first_class['start_time']}-{first_class['end_time']}")
            print(f"    Subject: {first_class['subject']} ({first_class['course_code']})")
            if first_class['teacher']:
                print(f"    Teacher: {first_class['teacher']}")
            if first_class['room']:
                print(f"    Room: {first_class['room']}")

