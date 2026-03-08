import re
import json
from typing import Dict, List, Tuple

class ScheduleParser:
    """
    Parser for university class schedules with proper handling of malformed PDF text.
    Extracts schedule data for different programs and organizes by batch, semester, and day.
    """
    
    DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
    COURSE_CODE_PATTERN = r'#([A-Z]+[A-Z0-9-]+)'
    
    def __init__(self, filepath: str):
        self.filepath = filepath
        self.schedules = []
        self.parsed_data = {}
        
    def read_file(self) -> str:
        """Read the input file and return its content."""
        with open(self.filepath, 'r', encoding='utf-8') as f:
            return f.read()
    
    def extract_program_blocks(self, content: str) -> List[Tuple[str, str]]:
        """
        Extract individual program schedules.
        Returns list of tuples: (program_header, program_content)
        """
        # Split by "Schedule for:" pattern to identify program blocks
        pattern = r'(Schedule for:.*?)(?=Schedule for:|$)'
        blocks = re.findall(pattern, content, re.DOTALL)
        return blocks
    
    def parse_program_header(self, header_line: str) -> Dict:
        """Extract program information from header line."""
        # Header format: "Schedule for: BS in Cyber Security Regular 0 ( 2025-2029 ) Semester#2"
        match = re.search(r'Schedule for:\s*(.*)', header_line)
        if not match:
            return {}
        
        prog_info = match.group(1).strip()
        
        # Extract program name, batch info, and semester
        program_match = re.match(r'(.*?)\s*\(\s*([\d-]+)\s*\)(.*)', prog_info)
        if program_match:
            program_name = program_match.group(1).strip()
            batch_year = program_match.group(2).strip()
            semester_info = program_match.group(3).strip()
            
            return {
                'program_name': program_name,
                'batch_year': batch_year,
                'semester_info': semester_info,
                'full_header': f"Schedule for: {prog_info}"
            }
        return {'full_header': f"Schedule for: {prog_info}"}
    
    def normalize_schedule_text(self, text: str) -> str:
        """
        Normalize the schedule text by removing unnecessary line breaks
        within time entries and class information.
        """
        # First, replace actual newlines within specific patterns
        # Replace line breaks within time ranges (e.g., "10:00 AM - 11:00\nAM" -> "10:00 AM - 11:00 AM")
        text = re.sub(r'(\d{1,2}:\d{2}\s+(?:AM|PM))\s*\n\s*(?=(?:AM|PM))', r'\1 ', text)
        
        # Replace newlines between course name and code
        text = re.sub(r'([A-Za-z\s\-&/()]+?)\s*\n\s*(#[A-Z]+[A-Z0-9-]+)', r'\1 \2', text)
        
        # Replace other newlines with spaces
        text = re.sub(r'\n+', ' ', text)
        
        # Clean up multiple spaces
        text = re.sub(r'\s+', ' ', text)
        
        return text
    
    def extract_classes_from_program(self, program_content: str) -> Dict[str, List[Dict]]:
        """
        Extract all classes from program content using pattern matching.
        Uses regex to find complete class entries: Day Time Course#Code Teacher Building Room
        """
        day_classes = {day: [] for day in self.DAYS}
        
        # Normalize the text first
        normalized = self.normalize_schedule_text(program_content)
        
        # Pattern to find class entries:
        # Day + Time + Course + Code + Teacher + Department + Room
        # More flexible pattern that handles the malformed text
        
        # First, let's split by day markers and process each section
        for day_name in self.DAYS:
            # Find all occurrences of this day
            day_pattern = rf'\b{day_name}\b'
            
            # Find positions of this day in normalized text
            day_positions = [(m.start(), m.end()) for m in re.finditer(day_pattern, normalized)]
            
            for day_idx, (day_start, day_end) in enumerate(day_positions):
                # Find the text from this day until the next day or end of text
                if day_idx + 1 < len(day_positions) and day_positions[day_idx + 1][0] > day_end:
                    block_end = day_positions[day_idx + 1][0]
                else:
                    # Find next day after this one
                    next_day_match = None
                    for other_day in self.DAYS:
                        if other_day == day_name:
                            continue
                        match = re.search(rf'\b{other_day}\b', normalized[day_end:])
                        if match:
                            if next_day_match is None:
                                next_day_match = day_end + match.start()
                            else:
                                next_day_match = min(next_day_match, day_end + match.start())
                    
                    block_end = next_day_match if next_day_match else len(normalized)
                
                # Extract the block for this day
                block = normalized[day_start:block_end]
                
                # Parse classes in this block by looking for time patterns
                classes = self._parse_day_block(block, day_name)
                day_classes[day_name].extend(classes)
        
        return day_classes
    
    def _parse_day_block(self, block: str, day: str) -> List[Dict]:
        """
        Parse a day block to extract individual classes.
        """
        classes = []
        
        # Find all time patterns (e.g., "8:00 AM - 9:30 AM")
        time_pattern = r'([\d]{1,2}:[\d]{2}\s+(?:AM|PM)\s*-\s*[\d]{1,2}:[\d]{2}\s+(?:AM|PM))'
        time_matches = list(re.finditer(time_pattern, block, re.IGNORECASE))
        
        # For each time found, extract the class info
        for time_idx, time_match in enumerate(time_matches):
            time_str = time_match.group(1).strip()
            
            # Find the end of this class entry (start of next time or end of block)
            if time_idx + 1 < len(time_matches):
                class_end = time_matches[time_idx + 1].start()
            else:
                class_end = len(block)
            
            # Extract text from start of time to end of class
            class_text = block[time_match.start():class_end].strip()
            
            # Parse this class entry
            class_info = self._extract_class_details(class_text, day, time_str)
            if class_info:
                classes.append(class_info)
        
        return classes
    
    def _extract_class_details(self, class_text: str, day: str, time_str: str) -> Dict:
        """
        Extract course, teacher, and room details from class text.
        """
        class_info = {
            'day': day,
            'time': time_str
        }
        
        # Extract course code and name
        # Pattern: "CourseName #COURSECODE" where course code ends with a number
        course_match = re.search(r'([A-Za-z\s\-&/()]+?)\s*#([A-Z]+[A-Z0-9-]*\d)(?:\s|$)', class_text)
        
        if course_match:
            course_name = course_match.group(1).strip()
            course_code = course_match.group(2).strip()
            
            # Clean course name - remove leading "AM" or "PM" if present
            course_name = re.sub(r'^\s*(?:AM|PM)\s+', '', course_name).strip()
            
            class_info['course_name'] = course_name
            class_info['course_code'] = course_code
            
            # Extract teacher - text after course code until we hit building/room pattern
            # Building/room patterns: "IAH CR-", "MAB CR-", "Physics Hall", "Chemistry Hall", etc.
            remaining_text = class_text[course_match.end():].strip()
            
            # Find building/room start
            building_pattern = r'(?:IAH|MAB|AKM|CyberL|Pharmacy Hall|Physics Hall|Chemistry Hall|Statistics Hall|Science Maryam Hall|L-\d+|CR-\d+)'
            building_match = re.search(building_pattern, remaining_text)
            
            if building_match:
                # Everything before building info is teacher info
                teacher_text = remaining_text[:building_match.start()].strip()
                building_room_text = remaining_text[building_match.start():].strip()
            else:
                teacher_text = remaining_text
                building_room_text = ""
            
            # Clean teacher name
            teacher_text = teacher_text.replace('\n', ' ')
            teacher_text = re.sub(r'\s+', ' ', teacher_text).strip()
            
            # Remove "Department of X" and "Technology" from teacher
            teacher_text = re.sub(r'\s*Department of [^D]*?(?=\s|$)', '', teacher_text, flags=re.IGNORECASE)
            teacher_text = re.sub(r'\s+Technology\s*$', '', teacher_text, flags=re.IGNORECASE)
            teacher_text = re.sub(r'\s+Science\s+', ' Science ', teacher_text)  # Clean up extra spaces around "Science"
            
            # Remove "(Practical)" or similar tags
            teacher_text = re.sub(r'\s*\([^)]*Practical[^)]*\)', '', teacher_text, flags=re.IGNORECASE)
            teacher_text = re.sub(r'\s*\([^)]*Lab[^)]*\)', '', teacher_text, flags=re.IGNORECASE)
            
            # Remove building codes from teacher
            teacher_text = re.sub(r'\s+(?:IAH|MAB|AKM|CyberL|Physics Hall|Chemistry Hall|Pharmacy Hall|Statistics Hall|Science Maryam Hall).*$', '', teacher_text, flags=re.IGNORECASE)
            
            # Clean up remaining spaces
            teacher_text = re.sub(r'\s+', ' ', teacher_text).strip()
            
            if teacher_text and teacher_text.lower() not in ["be allocated", "to be allocated"]:
                class_info['teacher'] = teacher_text
            elif "allocated" in teacher_text.lower():
                class_info['teacher'] = "To be allocated"
            
            # Extract department and room
            if building_room_text:
                # Department is usually "Department of X" or single word like "IAH", "MAB"
                dept_match = re.search(r'(Department of [^D]*?|[A-Z]{2,3})(?=\s+(?:CR|L|CyberL|Pharmacy|Physics|Chemistry|Statistics))', building_room_text)
                if dept_match:
                    class_info['department'] = dept_match.group(1).strip()
                
                # Room is the last part with CR-XXX or L-XXX or hall name with or without parentheses
                room_match = re.search(r'((?:CR|L|CyberL)-\d+(?:\s*\([^)]+\))?|(?:Pharmacy|Physics|Chemistry|Statistics|Science Maryam)\s+Hall)', building_room_text)
                if room_match:
                    class_info['room'] = room_match.group(1).strip()
        
        # Only return if we have at least course and code
        if 'course_code' in class_info and 'course_name' in class_info:
            return class_info
        
        return None
    
    def parse_schedule(self) -> Dict:
        """
        Main parsing method: Parse entire schedule file.
        Uses nested loops to organize schedules by program and day.
        """
        content = self.read_file()
        program_blocks = self.extract_program_blocks(content)
        
        # Outer loop: Process each program/batch schedule
        for block in program_blocks:
            if not block.strip():
                continue
            
            # Extract first line (header with program info)
            lines = block.split('\n')
            header_line = None
            content_start = 0
            
            for idx, line in enumerate(lines):
                if line.strip().startswith('Schedule for:'):
                    header_line = line.strip()
                    content_start = idx + 1
                    break
            
            if not header_line:
                continue
            
            program_header = self.parse_program_header(header_line)
            program_key = program_header.get('full_header', 'Unknown')
            
            # Extract program content (everything after header line)
            program_content = '\n'.join(lines[content_start:])
            
            # Inner loop: Extract classes for each day
            day_classes = self.extract_classes_from_program(program_content)
            
            # Store parsed data
            self.parsed_data[program_key] = {
                'header': program_header,
                'schedule': day_classes
            }
        
        return self.parsed_data
    
    def save_to_json(self, output_path: str = None) -> str:
        """Save parsed data to JSON file."""
        if not self.parsed_data:
            self.parse_schedule()
        
        if output_path is None:
            output_path = self.filepath.rsplit('.', 1)[0] + '_parsed.json'
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(self.parsed_data, f, indent=2, ensure_ascii=False)
        
        return output_path
    
    def print_summary(self):
        """Print a summary of parsed schedules."""
        if not self.parsed_data:
            self.parse_schedule()
        
        print("=" * 80)
        print("SCHEDULE SUMMARY")
        print("=" * 80)
        
        for program_key, program_data in self.parsed_data.items():
            print(f"\n{program_key}")
            print("-" * 80)
            
            schedule = program_data.get('schedule', {})
            for day in self.DAYS:
                classes = schedule.get(day, [])
                if classes:
                    print(f"\n{day.upper()}:")
                    for cls in classes:
                        if cls:
                            time = cls.get('time', 'N/A')
                            course = cls.get('course_name', 'N/A')
                            code = cls.get('course_code', 'N/A')
                            teacher = cls.get('teacher', 'N/A')
                            room = cls.get('room', 'N/A')
                            print(f"  {time:20} | {course:30} ({code:15}) | {teacher:20} | {room}")


def main():
    """Main execution function."""
    import os
    
    # Define file path
    file_path = os.path.join(
        os.path.dirname(__file__),
        'IT-Dept_All-Program-Schedule_07-Mar-2026_18-50-41_extracted.txt'
    )
    
    if not os.path.exists(file_path):
        print(f"Error: File not found at {file_path}")
        return
    
    # Create parser and parse schedule
    print("Parsing schedule file...")
    parser = ScheduleParser(file_path)
    parser.parse_schedule()
    
    # Print summary
    parser.print_summary()
    
    # Save to JSON
    json_path = parser.save_to_json()
    print(f"\n✓ Parsed data saved to: {json_path}")


if __name__ == "__main__":
    main()
