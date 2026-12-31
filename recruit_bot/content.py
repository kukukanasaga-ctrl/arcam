"""Bilingual (Khmer / English) prompts, options, and field labels."""

import re

DEFAULT_JOB = (
    "ARC Solopreneurship Program\n\n"
    "Job description is not ready yet. Please check again soon.\n"
    "ព័ត៌មានការងារមិនទាន់រួចរាល់នៅឡើយទេ។"
)

UNI_OPTIONS = [
    "AUPP",
    "RUPP",
    "ITC",
    "CADT",
    "Paragon International University",
    "Passerelles Numériques Cambodia (PNC)",
    "ABA Bank",
    "Smart Axiata",
    "Wing Bank",
    "Freelancer / Self-employed",
]

HOUR_OPTIONS = ["Less than 10", "10 to 20", "20 to 30", "30+ (full-time)"]

SOURCE_OPTIONS = ["LinkedIn", "Facebook", "Telegram", "University", "Events", "ARC website"]

FIELD_LABELS = [
    ("full_name", "ឈ្មោះ / Name"),
    ("email", "អ៊ីមែល / Email"),
    ("username", "Telegram"),
    ("phone", "ទូរស័ព្ទ / Phone"),
    ("university", "សាលា ឬការងារ / University or work"),
    ("idea", "គំនិត / Idea"),
    ("why_now", "ហេតុអ្វីពេលនេះ / Why now"),
    ("past_projects", "គម្រោងពីមុន / Past projects"),
    ("hours", "ម៉ោង/សប្តាហ៍ / Hours per week"),
    ("source", "តាមណា / Source"),
]

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,32}$")

CONSENT_Q = (
    "តើអ្នកមានអាយុ 18 ឆ្នាំឡើងទៅ ហើយយល់ព្រមឲ្យយើងរក្សាទុកពាក្យសុំ និងប្រើ AI (Groq) ដើម្បីសង្ខេបវាទេ? "
    "មនុស្សជាអ្នកសម្រេចចិត្ត។\n"
    "Are you 18 or older, and do you agree that we store your application and use an AI (Groq) "
    "to help summarise it? People make every decision."
)

IDEA_Q = (
    "6/10 — គំនិតអាជីវកម្មរបស់អ្នកជាអ្វី? អ្នកណាមានបញ្ហា ហើយអ្នកនឹងដោះស្រាយបញ្ហានោះយ៉ាងដូចម្តេច?\n"
    "What is your business idea? Who has the problem, and how will you solve it?\n"
    "គន្លឹះ៖ សរសេរ ៣ ទៅ ៥ ប្រយោគ។\nHint: write 3 to 5 sentences."
)

WHY_Q = (
    "7/10 — ហេតុអ្វីបានជាពេលនេះជាពេលសមស្របសម្រាប់គំនិតនេះ?\n"
    "Why is now the right time for this idea?"
)

PAST_Q = (
    "8/10 — តើអ្នកធ្លាប់បង្កើតអ្វីខ្លះពីមុន? សូមប្រាប់គម្រោងមួយ តួនាទីរបស់អ្នក និងតំណ (link) បើមាន។ "
    "តូច ឬមិនទាន់រួចក៏មិនអីទេ។\n"
    "What have you built before? Share one project, your role, and a link if you have one. "
    "It is fine if it is small or unfinished."
)

HOURS_Q = (
    "9/10 — ប៉ុន្មានម៉ោងក្នុងមួយសប្តាហ៍ដែលអ្នកអាចប្រើបាន?\n"
    "How many hours per week can you give?"
)

SOURCE_Q = "10/10 — តើអ្នកដឹងពីយើងតាមណា?\nHow did you hear about us?"
