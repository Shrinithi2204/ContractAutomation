"""
Synthetic Internship Dataset Generator
-------------------------------------
Creates two Excel files:
  1. intern_candidates_generated.xlsx  (100 records)
  2. job_descriptions_generated.xlsx   (100 records)

The column names and order match the supplied example CSV files.
All generated people, contact details, ID numbers, and records are fictional.

Run:
    python data_generator.py

Optional:
    python data_generator.py --records 100 --seed 42 --output-dir samples
"""

import argparse
import random
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font


INTERN_FIELDS = [
    "intern_id",
    "job_id",
    "intern_full_name",
    "intern_id_number",
    "intern_address",
    "intern_email",
    "intern_phone",
    "intern_university",
    "intern_major",
    "start_date",
    "end_date",
    "stipend_currency",
    "stipend_amount",
    "stipend_frequency",
    "payment_method",
    "payment_schedule",
    "contract_date",
    "company_signature_date",
    "intern_signature_date",
]

JOB_FIELDS = [
    "job_id",
    "job_title",
    "department",
    "supervisor_name",
    "supervisor_title",
    "work_location",
    "work_arrangement",
    "job_description",
    "learning_objectives",
    "work_schedule",
    "weekly_hours",
    "benefits_description",
    "notice_period_days",
]


# Job templates provide varied but internally consistent internship roles.
JOB_TEMPLATES = [
    {
        "code": "ENG",
        "title": "Backend Engineering Intern",
        "department": "Engineering",
        "supervisor": "Budi Santoso",
        "supervisor_title": "Engineering Manager",
        "description": [
            "Assist in building and maintaining REST APIs using Python and FastAPI.",
            "Write unit tests and participate in code reviews.",
            "Support database schema optimization and query debugging.",
        ],
        "objectives": [
            "Ship at least one API feature from development through testing.",
            "Gain hands-on experience with CI/CD pipelines and automated testing.",
        ],
        "arrangement": "Hybrid (3 days onsite)",
        "schedule": "Monday–Friday, 09:00–17:00",
        "benefits": "Lunch allowance and company laptop provided",
    },
    {
        "code": "MKT",
        "title": "Digital Marketing Intern",
        "department": "Marketing",
        "supervisor": "Siti Rahmawati",
        "supervisor_title": "Marketing Lead",
        "description": [
            "Coordinate social media content calendars and campaign copywriting.",
            "Track engagement metrics and compile weekly performance summaries.",
            "Assist in market research and competitor analysis.",
        ],
        "objectives": [
            "Plan and execute one multi-channel promotional campaign.",
            "Develop skills in analytics dashboards and conversion reporting.",
        ],
        "arrangement": "Hybrid (2 days onsite)",
        "schedule": "Monday–Friday, 09:00–17:00",
        "benefits": "Transport allowance and event pass access",
    },
    {
        "code": "FIN",
        "title": "Finance & Operations Intern",
        "department": "Finance",
        "supervisor": "Hendra Gunawan",
        "supervisor_title": "Finance Manager",
        "description": [
            "Assist with accounts payable and receivable reconciliation.",
            "Organize vendor invoices and verify expense claims.",
            "Support preparation of financial reports using spreadsheets.",
        ],
        "objectives": [
            "Complete one monthly close cycle alongside the finance team.",
            "Build practical skills in financial reporting and audit readiness.",
        ],
        "arrangement": "Onsite",
        "schedule": "Monday–Friday, 08:30–16:30",
        "benefits": "Lunch allowance and transport stipend",
    },
    {
        "code": "DAT",
        "title": "Data Analyst Intern",
        "department": "Data & Analytics",
        "supervisor": "Dewi Lestari",
        "supervisor_title": "Analytics Manager",
        "description": [
            "Clean and validate operational datasets using Python and SQL.",
            "Build dashboards and summarize business performance trends.",
            "Assist with ad hoc analysis and data documentation.",
        ],
        "objectives": [
            "Deliver one dashboard with documented business metrics.",
            "Improve skills in SQL, data visualization, and analytical storytelling.",
        ],
        "arrangement": "Hybrid (3 days onsite)",
        "schedule": "Monday–Friday, 09:00–17:00",
        "benefits": "Learning budget and company laptop provided",
    },
    {
        "code": "HR",
        "title": "Human Resources Intern",
        "department": "People & Culture",
        "supervisor": "Maya Putri",
        "supervisor_title": "HR Business Partner",
        "description": [
            "Assist with interview scheduling and candidate communication.",
            "Maintain employee records and support onboarding activities.",
            "Prepare recruitment and workforce administration reports.",
        ],
        "objectives": [
            "Coordinate one recruitment or onboarding workflow.",
            "Develop skills in HR administration and professional communication.",
        ],
        "arrangement": "Onsite",
        "schedule": "Monday–Friday, 09:00–17:00",
        "benefits": "Meal allowance and access to internal training",
    },
    {
        "code": "UX",
        "title": "UI/UX Design Intern",
        "department": "Product Design",
        "supervisor": "Rizky Pranata",
        "supervisor_title": "Product Design Lead",
        "description": [
            "Create wireframes and interactive prototypes for product features.",
            "Assist with usability testing and user-feedback analysis.",
            "Maintain design-system components and interface documentation.",
        ],
        "objectives": [
            "Present one tested prototype with a clear design rationale.",
            "Build experience in user research, prototyping, and design systems.",
        ],
        "arrangement": "Hybrid (2 days onsite)",
        "schedule": "Monday–Friday, 09:00–17:00",
        "benefits": "Design software access and learning budget",
    },
    {
        "code": "BD",
        "title": "Business Development Intern",
        "department": "Business Development",
        "supervisor": "Arif Nugroho",
        "supervisor_title": "Business Development Manager",
        "description": [
            "Research prospective clients and maintain lead information.",
            "Prepare presentation materials and support client meetings.",
            "Track pipeline activity and compile weekly progress reports.",
        ],
        "objectives": [
            "Contribute to one prospecting campaign and review its results.",
            "Develop skills in market research, presentations, and CRM workflows.",
        ],
        "arrangement": "Hybrid (2 days onsite)",
        "schedule": "Monday–Friday, 09:00–17:00",
        "benefits": "Transport allowance and client-event access",
    },
    {
        "code": "QA",
        "title": "Software QA Intern",
        "department": "Quality Assurance",
        "supervisor": "Andi Saputra",
        "supervisor_title": "QA Lead",
        "description": [
            "Execute functional test cases and document software defects.",
            "Assist in preparing automated tests for web applications.",
            "Verify fixes and maintain regression-test documentation.",
        ],
        "objectives": [
            "Create and execute a test suite for one application module.",
            "Gain experience with defect tracking and software testing.",
        ],
        "arrangement": "Hybrid (3 days onsite)",
        "schedule": "Monday–Friday, 09:00–17:00",
        "benefits": "Company laptop and technical training",
    },
    {
        "code": "COM",
        "title": "Content Writing Intern",
        "department": "Communications",
        "supervisor": "Nadia Permata",
        "supervisor_title": "Communications Manager",
        "description": [
            "Draft and proofread articles, newsletters, and website content.",
            "Research topics and verify information before publication.",
            "Coordinate revisions with internal contributors.",
        ],
        "objectives": [
            "Publish a portfolio of reviewed content pieces.",
            "Improve research, editing, and audience-focused writing skills.",
        ],
        "arrangement": "Hybrid (2 days onsite)",
        "schedule": "Monday–Friday, 09:00–17:00",
        "benefits": "Editorial mentoring and event access",
    },
    {
        "code": "OPS",
        "title": "Supply Chain Intern",
        "department": "Operations",
        "supervisor": "Fajar Wibowo",
        "supervisor_title": "Operations Manager",
        "description": [
            "Monitor inventory and update purchase and delivery trackers.",
            "Assist with supplier coordination and order documentation.",
            "Analyze logistics performance and delivery exceptions.",
        ],
        "objectives": [
            "Prepare one supply-chain performance summary.",
            "Develop skills in inventory control and operational analysis.",
        ],
        "arrangement": "Onsite",
        "schedule": "Monday–Friday, 08:30–16:30",
        "benefits": "Lunch allowance and transport stipend",
    },
]


# International candidate locations. The generated addresses are fictional.
CITIES = [
    ("Singapore", "Central Region, Singapore"),
    ("Singapore", "East Region, Singapore"),
    ("Singapore", "North-East Region, Singapore"),
    ("Singapore", "West Region, Singapore"),
    ("Chennai", "Tamil Nadu, India"),
    ("Bengaluru", "Karnataka, India"),
    ("Mumbai", "Maharashtra, India"),
    ("Delhi", "Delhi, India"),
    ("Hyderabad", "Telangana, India"),
    ("Kochi", "Kerala, India"),
    ("Kuala Lumpur", "Federal Territory, Malaysia"),
    ("Penang", "Penang, Malaysia"),
    ("Jakarta", "DKI Jakarta, Indonesia"),
    ("Bandung", "West Java, Indonesia"),
    ("Manila", "Metro Manila, Philippines"),
    ("Quezon City", "Metro Manila, Philippines"),
    ("Bangkok", "Bangkok, Thailand"),
    ("Ho Chi Minh City", "Ho Chi Minh City, Vietnam"),
    ("Colombo", "Western Province, Sri Lanka"),
    ("Dhaka", "Dhaka Division, Bangladesh"),
    ("London", "England, United Kingdom"),
    ("Toronto", "Ontario, Canada"),
    ("Sydney", "New South Wales, Australia"),
    ("Dubai", "Dubai, United Arab Emirates"),
]

UNIVERSITIES = [
    "National University of Singapore",
    "Nanyang Technological University",
    "Singapore Management University",
    "Singapore University of Technology and Design",
    "Sathyabama Institute of Science and Technology",
    "Anna University",
    "Indian Institute of Technology Madras",
    "University of Madras",
    "Christ University",
    "University of Mumbai",
    "Universiti Malaya",
    "Universiti Sains Malaysia",
    "Universitas Indonesia",
    "Institut Teknologi Bandung",
    "De La Salle University",
    "University of the Philippines",
    "Chulalongkorn University",
    "Vietnam National University",
    "University of Colombo",
    "University of Dhaka",
    "University of London",
    "University of Toronto",
    "University of Sydney",
    "American University of Sharjah",
]

MAJORS = [
    "Computer Science",
    "Information Systems",
    "Management",
    "Accounting",
    "Business Analytics",
    "Information Technology",
    "Communication Studies",
    "Psychology",
    "Industrial Engineering",
    "Visual Communication Design",
]

# Names from a range of cultural and linguistic backgrounds.
FIRST_NAMES = [
    # Chinese / East Asian
    "Wei", "Jia", "Mei", "Hui", "Li", "Ying", "Jun", "Xinyi", "Ming",
    "Zhi", "Hana", "Minji", "Yuna", "Sora", "Haruto", "Ren",
    # Malay / Southeast Asian
    "Aisyah", "Nur", "Amir", "Farah", "Haziq", "Siti", "Izzah", "Aiman",
    "Nadia", "Alya", "Putri", "Dewi", "Rizky", "Aditya", "Anisa",
    # Indian / South Asian
    "Arjun", "Priya", "Kavya", "Rahul", "Ananya", "Ishaan", "Meera",
    "Aarav", "Divya", "Karthik", "Nisha", "Rohan", "Aditi", "Vikram",
    "Sneha", "Dhanush", "Keerthana", "Sanjay", "Isha", "Varun",
    # European / international
    "Olivia", "Ethan", "Sophie", "Lucas", "Amelia", "Noah", "Isabella",
    "Daniel", "Mia", "Oliver", "Chloe", "Alexander", "Emma", "Leo",
    # Middle Eastern / African
    "Omar", "Layla", "Zara", "Yusuf", "Amira", "Fatima", "Amina",
    "Malik", "Leila", "Samira", "Kwame", "Ayo", "Zainab", "Idris",
]

LAST_NAMES = [
    # Chinese / East Asian
    "Tan", "Lim", "Lee", "Wong", "Chen", "Ng", "Chua", "Goh", "Koh",
    "Zhang", "Liu", "Wang", "Kim", "Park", "Sato", "Yamamoto",
    # Malay / Southeast Asian
    " bin Abdullah", " binti Hassan", "Rahman", "Ismail", "Hassan",
    "Wijaya", "Santoso", "Pratama", "Putri", "Nugroho", "Saputra",
    "Santos", "Reyes", "Cruz", "Garcia", "Nguyen", "Tran", "Pham",
    # Indian / South Asian
    "Patel", "Sharma", "Iyer", "Nair", "Reddy", "Kumar", "Rao",
    "Krishnan", "Menon", "Pillai", "Singh", "Khan", "Perera", "Fernando",
    "Sen", "Das", "Chatterjee", "Subramaniam",
    # European / international
    "Smith", "Brown", "Wilson", "Taylor", "Martin", "Anderson",
    "Thomas", "Johnson", "Clark", "Miller", "Dubois", "Müller",
    # Middle Eastern / African
    "Haddad", "Rahimi", "Khalil", "Farouk", "Ahmed", "Okafor",
    "Mensah", "Diallo", "Abebe", "Ndlovu",
]

STREET_NAMES = [
    "Orchard", "Clementi", "Tampines", "Ang Mo Kio", "Jurong",
    "Anna Salai", "T Nagar", "Adyar", "MG Road", "Brigade Road",
    "Bandra", "Park Street", "Bukit Bintang", "Jalan Ampang",
    "Sudirman", "Merdeka", "Roxas Boulevard", "Sukhumvit",
    "Nguyen Hue", "Galle Road", "Oxford", "King Street",
    "George Street", "Sheikh Zayed",
]


def format_date(value):
    """Format dates like the supplied CSV examples."""
    return value.strftime("%B %d, %Y").replace(" 0", " ")


def make_job_records(record_count, rng):
    """Create job records with unique job IDs and the exact example fields."""
    jobs = []

    for index in range(record_count):
        template = JOB_TEMPLATES[index % len(JOB_TEMPLATES)]
        team_number = index // len(JOB_TEMPLATES) + 1
        job_id = f"JOB-{template['code']}-{index + 1:03d}"

        title = template["title"]
        if team_number > 1:
            title = f"{title} (Team {team_number})"

        city, _ = rng.choice(CITIES)
        location = "Jakarta Head Office" if index % 3 else f"{city} Office"

        jobs.append({
            "job_id": job_id,
            "job_title": title,
            "department": template["department"],
            "supervisor_name": template["supervisor"],
            "supervisor_title": template["supervisor_title"],
            "work_location": location,
            "work_arrangement": template["arrangement"],
            "job_description": "- " + "\n- ".join(template["description"]),
            "learning_objectives": "- " + "\n- ".join(template["objectives"]),
            "work_schedule": template["schedule"],
            "weekly_hours": 40,
            "benefits_description": template["benefits"],
            "notice_period_days": rng.choice([14, 14, 14, 30]),
        })

    return jobs


def make_intern_records(record_count, job_records, rng):
    """Create candidate records linked to a job_id in the generated job file."""
    interns = []
    contract_base = date(2026, 12, 27)
    internship_base = date(2027, 1, 5)

    for index in range(record_count):
        first_name = rng.choice(FIRST_NAMES)
        last_name = rng.choice(LAST_NAMES)
        city, region = rng.choice(CITIES)
        university = rng.choice(UNIVERSITIES)

        start_date = internship_base + timedelta(days=rng.randint(0, 180))
        duration_months = rng.choice([3, 4, 6, 8])
        end_date = start_date + timedelta(days=30 * duration_months)

        contract_date = contract_base + timedelta(days=rng.randint(0, 30))
        company_signature_date = contract_date
        intern_signature_date = contract_date + timedelta(days=rng.randint(0, 3))

        # The 16-digit number is deliberately fictional, not a real national ID.
        synthetic_id_number = 9000000000000000 + index + 1
        email_name = f"{first_name}.{last_name}".lower()
        email = f"{email_name}.{index + 1:03d}@example.com"

        job = rng.choice(job_records)

        street = rng.choice(STREET_NAMES)
        if "India" in region:
            address = f"{street} Road, No. {rng.randint(1, 200)}, {city}, {region}"
        elif "Singapore" in region:
            address = f"{street} Street, Block {rng.randint(10, 900)}, {city}, {region}"
        elif "Indonesia" in region:
            address = f"Jl. {street} No. {rng.randint(1, 200)}, {city}, {region}"
        else:
            address = f"{street} Street, No. {rng.randint(1, 200)}, {city}, {region}"

        interns.append({
            "intern_id": f"INT-2027-{index + 1:03d}",
            "job_id": job["job_id"],
            "intern_full_name": f"{first_name} {last_name}",
            "intern_id_number": str(synthetic_id_number),  # text, so Excel keeps all 16 digits
            "intern_address": address,
            "intern_email": email,
            "intern_phone": f"+62 800-000-{index + 1:04d}",
            "intern_university": university,
            "intern_major": rng.choice(MAJORS),
            "start_date": format_date(start_date),
            "end_date": format_date(end_date),
            "stipend_currency": "IDR",
            "stipend_amount": f"{rng.choice([3000000, 3250000, 3500000, 3750000, 4000000]):,}",
            "stipend_frequency": "month",
            "payment_method": rng.choice(["bank transfer", "bank transfer", "e-wallet"]),
            "payment_schedule": rng.choice(["the 25th day", "the last working day"]),
            "contract_date": format_date(contract_date),
            "company_signature_date": format_date(company_signature_date),
            "intern_signature_date": format_date(intern_signature_date),
        })

    return interns


def write_xlsx(file_path, fieldnames, records):
    """Write one Excel sheet while preserving the exact field order."""
    book = Workbook()
    sheet = book.active
    sheet.append(fieldnames)
    for record in records:
        sheet.append([record[name] for name in fieldnames])

    for cell in sheet[1]:
        cell.font = Font(bold=True)
        sheet.column_dimensions[cell.column_letter].width = max(18, len(cell.value) + 2)
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    sheet.freeze_panes = "A2"
    book.save(file_path)


def generate_datasets(record_count=100, output_dir=".", seed=None):
    """Generate both datasets and return their output paths."""
    if record_count < 1:
        raise ValueError("The number of records must be at least 1.")

    rng = random.Random(seed)
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)

    jobs = make_job_records(record_count, rng)
    interns = make_intern_records(record_count, jobs, rng)

    jobs_file = output_path / "job_descriptions_generated.xlsx"
    interns_file = output_path / "intern_candidates_generated.xlsx"

    write_xlsx(jobs_file, JOB_FIELDS, jobs)
    write_xlsx(interns_file, INTERN_FIELDS, interns)

    # Basic validation before reporting success.
    assert len(jobs) == record_count
    assert len(interns) == record_count
    assert len({row["job_id"] for row in jobs}) == record_count
    assert len({row["intern_id"] for row in interns}) == record_count
    assert all(row["job_id"] in {job["job_id"] for job in jobs} for row in interns)

    return interns_file, jobs_file


def main():
    parser = argparse.ArgumentParser(
        description="Generate synthetic intern-candidate and job-description Excel files."
    )
    parser.add_argument(
        "--records",
        type=int,
        default=100,
        help="Number of rows to generate in EACH file (default: 100).",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=None,
        help="Optional random seed. Reusing a seed reproduces the same data.",
    )
    parser.add_argument(
        "--output-dir",
        default=Path(__file__).parent / "samples",
        help="Folder in which the Excel files will be saved (default: samples).",
    )
    args = parser.parse_args()

    interns_file, jobs_file = generate_datasets(
        record_count=args.records,
        output_dir=args.output_dir,
        seed=args.seed,
    )

    print("\nDataset generation completed successfully.")
    print(f"Intern candidates : {interns_file} ({args.records} records)")
    print(f"Job descriptions  : {jobs_file} ({args.records} records)")
    print("All candidate job_id values reference a generated job record.")
    print("NOTE: All generated data is fictional and for testing/demo use only.")


if __name__ == "__main__":
    main()