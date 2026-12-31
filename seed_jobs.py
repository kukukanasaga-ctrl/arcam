"""Seed example job positions with full details and FAQ content.

Run from the repository root:

    .venv/Scripts/python.exe seed_jobs.py

Re-running updates the seeded positions in place without creating duplicates.
"""

from recruit_bot.config import DB_PATH, load_env
from recruit_bot.db import (
    create_job,
    init_db,
    list_jobs,
    update_job,
    update_job_faq,
)

COMPANY = "ARC"
LOCATION = "Phnom Penh, Cambodia (Hybrid)"
CONTACT = "Use the Ask a question button in this bot to reach the ARC hiring team."
HOW_TO_APPLY = (
    "Tap the Apply button below and complete the short Telegram application form. "
    "We review every application and contact shortlisted candidates for an interview."
)
DATES = "Applications are open now — we interview on a rolling basis until the role is filled."

JOBS = [
    {
        "title": "Backend Development",
        "fields": {
            "title": "Backend Development",
            "company": COMPANY,
            "location": LOCATION,
            "employment_type": "Full-time",
            "salary": "Competitive, based on experience",
            "experience": "2+ years building production backends",
            "description": (
                "About the role\n"
                "We are looking for a Backend Developer to design and build the services that power "
                "ARC's products and internal tools. You will work closely with product, design, and "
                "frontend teammates to turn ideas into reliable, secure APIs and data pipelines.\n\n"
                "Responsibilities\n"
                "• Design, build, and maintain REST APIs and backend services.\n"
                "• Model data and work with relational databases (SQL, migrations, indexing).\n"
                "• Integrate third-party services such as payment, messaging, and AI APIs.\n"
                "• Write tests, monitor production systems, and troubleshoot issues.\n"
                "• Review code and contribute to engineering standards and documentation."
            ),
            "requirements": (
                "• 2+ years of professional backend development experience.\n"
                "• Strong knowledge of Python, Node.js, or a similar backend language.\n"
                "• Experience with relational databases such as PostgreSQL or MySQL.\n"
                "• Familiar with REST APIs, authentication, and secure coding practices.\n"
                "• Comfortable with Git, Linux, and cloud hosting (Render, AWS, or similar).\n"
                "• Good written and spoken English."
            ),
            "benefits": (
                "• Competitive salary based on experience.\n"
                "• Hybrid work with a flexible schedule.\n"
                "• Learning budget for courses, books, and conferences.\n"
                "• Work on meaningful products with a supportive, fast-moving team.\n"
                "• Growth path into senior or tech lead roles."
            ),
            "dates": DATES,
            "how_to_apply": HOW_TO_APPLY,
            "contact": CONTACT,
        },
        "faq_fields": {
            "cost": "Free to apply.",
            "equity": "Not offered for this role.",
            "schedule": "Full-time, Monday–Friday.",
            "location": "Phnom Penh, Cambodia — hybrid (2–3 days on-site per week).",
            "eligibility": "Open to candidates based in Cambodia with work authorization.",
            "language": "English; Khmer is a plus.",
            "telegram": "Message us through this bot using the Ask a question button.",
            "support_hours": "Monday–Friday, 9:00–17:00 (GMT+7).",
        },
        "faq_items": [
            {
                "q": "What does the technical interview look like?",
                "a": "A short conversation about your past projects followed by a practical backend "
                "exercise related to APIs and data modeling.",
            },
            {
                "q": "Which technologies will I work with?",
                "a": "Our stack is mainly Python and PostgreSQL with modern web APIs and cloud hosting. "
                "We value strong fundamentals over experience with a specific framework.",
            },
            {
                "q": "Is this role open to fresh graduates?",
                "a": "We prefer candidates with at least two years of production experience, but we will "
                "consider strong personal projects and internships.",
            },
            {
                "q": "Can I work remotely?",
                "a": "The role is hybrid, with a few days per week in our Phnom Penh office and the rest remote.",
            },
        ],
    },
    {
        "title": "AI Engineer",
        "fields": {
            "title": "AI Engineer",
            "company": COMPANY,
            "location": LOCATION,
            "employment_type": "Full-time",
            "salary": "Competitive, based on experience",
            "experience": "2+ years with ML/AI projects or an equivalent strong portfolio",
            "description": (
                "About the role\n"
                "We are hiring an AI Engineer to build practical AI features that improve how ARC "
                "recruits, communicates, and supports people. You will work across data, model "
                "integration, evaluation, and production reliability.\n\n"
                "Responsibilities\n"
                "• Design and ship LLM-powered features such as assistants, summarization, and screening support.\n"
                "• Build data pipelines and prompt/evaluation workflows for reliable model outputs.\n"
                "• Integrate model providers and vector databases safely and cost-effectively.\n"
                "• Monitor model quality, latency, and cost in production.\n"
                "• Collaborate with product and engineering to turn experiments into shipped features."
            ),
            "requirements": (
                "• 2+ years of practical experience in machine learning, NLP, or LLM applications.\n"
                "• Strong Python skills and experience with APIs and async services.\n"
                "• Familiarity with prompt engineering, RAG, embeddings, and evaluation methods.\n"
                "• Understanding of data privacy and responsible AI practices.\n"
                "• Ability to read research, test ideas quickly, and communicate clearly in English."
            ),
            "benefits": (
                "• Competitive salary based on experience.\n"
                "• Hybrid work and flexible hours.\n"
                "• Access to AI tools, learning budget, and mentorship.\n"
                "• High ownership — your work ships to real users quickly.\n"
                "• Supportive team that values experimentation and clear thinking."
            ),
            "dates": DATES,
            "how_to_apply": HOW_TO_APPLY,
            "contact": CONTACT,
        },
        "faq_fields": {
            "cost": "Free to apply.",
            "equity": "Not offered for this role.",
            "schedule": "Full-time, Monday–Friday.",
            "location": "Phnom Penh, Cambodia — hybrid (2–3 days on-site per week).",
            "eligibility": "Open to candidates based in Cambodia with work authorization.",
            "language": "English; Khmer is a plus.",
            "telegram": "Message us through this bot using the Ask a question button.",
            "support_hours": "Monday–Friday, 9:00–17:00 (GMT+7).",
        },
        "faq_items": [
            {
                "q": "Do I need to have trained my own models?",
                "a": "No. Most of our work is applying and evaluating existing models, building reliable "
                "pipelines, and designing good product experiences.",
            },
            {
                "q": "What tools do you use?",
                "a": "Python, hosted LLM APIs, PostgreSQL, and vector search tooling. We care more about "
                "sound judgement than experience with a specific vendor.",
            },
            {
                "q": "How is AI used in hiring at ARC?",
                "a": "AI helps summarize applications, but people make every hiring decision. We follow "
                "strict privacy and fairness practices.",
            },
            {
                "q": "What will I build first?",
                "a": "You will help improve our recruitment assistant and internal tools that read "
                "applications, surface insights, and support the hiring team.",
            },
        ],
    },
    {
        "title": "UX/UI Design",
        "fields": {
            "title": "UX/UI Design",
            "company": COMPANY,
            "location": LOCATION,
            "employment_type": "Full-time",
            "salary": "Competitive, based on experience",
            "experience": "2+ years designing digital products (portfolio required)",
            "description": (
                "About the role\n"
                "We are looking for a UX/UI Designer who can turn complex workflows into clear, "
                "welcoming experiences. You will own design from discovery and wireframes to "
                "polished interfaces and developer handoff.\n\n"
                "Responsibilities\n"
                "• Plan and conduct user interviews, usability tests, and journey mapping.\n"
                "• Create wireframes, prototypes, and high-fidelity UI in Figma.\n"
                "• Maintain a consistent visual language, components, and design tokens.\n"
                "• Work closely with developers to ensure designs are implemented faithfully.\n"
                "• Improve accessibility, clarity, and usability across web and mobile."
            ),
            "requirements": (
                "• 2+ years of UX/UI design experience with a strong portfolio.\n"
                "• Proficiency in Figma and modern prototyping and design systems.\n"
                "• Ability to explain design decisions and take feedback constructively.\n"
                "• Understanding of accessibility and responsive design principles.\n"
                "• Good written and spoken English; Khmer is a plus."
            ),
            "benefits": (
                "• Competitive salary based on experience.\n"
                "• Hybrid work with a flexible schedule.\n"
                "• Learning budget for design courses and tools.\n"
                "• Direct impact on products used by real people.\n"
                "• Collaborative team culture with room to shape the design practice."
            ),
            "dates": DATES,
            "how_to_apply": HOW_TO_APPLY,
            "contact": CONTACT,
        },
        "faq_fields": {
            "cost": "Free to apply.",
            "equity": "Not offered for this role.",
            "schedule": "Full-time, Monday–Friday.",
            "location": "Phnom Penh, Cambodia — hybrid (2–3 days on-site per week).",
            "eligibility": "Open to candidates based in Cambodia with work authorization.",
            "language": "English; Khmer is a plus.",
            "telegram": "Message us through this bot using the Ask a question button.",
            "support_hours": "Monday–Friday, 9:00–17:00 (GMT+7).",
        },
        "faq_items": [
            {
                "q": "What should I include in my portfolio?",
                "a": "Include 2–3 case studies that show the problem, your process, key decisions, and "
                "the final result. Personal projects are welcome if they show your thinking.",
            },
            {
                "q": "Which tools do you use?",
                "a": "Figma is our main design and prototyping tool. We also use collaborative "
                "whiteboards for discovery and planning.",
            },
            {
                "q": "Will I work with developers directly?",
                "a": "Yes. Designers partner closely with engineers from planning through "
                "implementation and QA.",
            },
            {
                "q": "Is a portfolio required?",
                "a": "Yes. A portfolio helps us understand how you think and solve problems. It can "
                "include professional work, coursework, or self-initiated projects.",
            },
        ],
    },
    {
        "title": "QA Engineer",
        "fields": {
            "title": "QA Engineer",
            "company": COMPANY,
            "location": LOCATION,
            "employment_type": "Full-time",
            "salary": "Competitive, based on experience",
            "experience": "2+ years in software quality assurance",
            "description": (
                "About the role\n"
                "We are hiring a QA Engineer to help us ship reliable software with confidence. "
                "You will design test plans, catch issues early, and work with developers to make "
                "quality part of every release.\n\n"
                "Responsibilities\n"
                "• Review requirements and create clear test plans, cases, and checklists.\n"
                "• Perform manual testing across web and mobile features.\n"
                "• Build and maintain automated tests for critical user flows.\n"
                "• Track and verify bugs through resolution and report release readiness.\n"
                "• Advocate for quality, usability, and edge cases during planning."
            ),
            "requirements": (
                "• 2+ years of experience in software testing or QA.\n"
                "• Strong understanding of test design, bug reporting, and regression testing.\n"
                "• Experience with at least one automation tool or framework "
                "(Playwright, Cypress, Selenium, or similar).\n"
                "• Familiarity with APIs, SQL, and browser developer tools.\n"
                "• Detail-oriented, proactive, and a clear communicator in English."
            ),
            "benefits": (
                "• Competitive salary based on experience.\n"
                "• Hybrid work with a flexible schedule.\n"
                "• Learning budget for QA and automation courses.\n"
                "• Work closely with product and engineering in a supportive team.\n"
                "• Clear growth path into senior QA or test automation roles."
            ),
            "dates": DATES,
            "how_to_apply": HOW_TO_APPLY,
            "contact": CONTACT,
        },
        "faq_fields": {
            "cost": "Free to apply.",
            "equity": "Not offered for this role.",
            "schedule": "Full-time, Monday–Friday.",
            "location": "Phnom Penh, Cambodia — hybrid (2–3 days on-site per week).",
            "eligibility": "Open to candidates based in Cambodia with work authorization.",
            "language": "English; Khmer is a plus.",
            "telegram": "Message us through this bot using the Ask a question button.",
            "support_hours": "Monday–Friday, 9:00–17:00 (GMT+7).",
        },
        "faq_items": [
            {
                "q": "What kind of testing will I do?",
                "a": "A mix of manual exploratory testing and automated regression tests, plus "
                "reviews of APIs and release checklists.",
            },
            {
                "q": "Do I need to write code?",
                "a": "You should be comfortable writing basic automated test scripts. The role works "
                "closely with developers and a modern automation framework.",
            },
            {
                "q": "How will success be measured?",
                "a": "Fewer escaped bugs, faster and more confident releases, and clear, useful bug "
                "reports that help the team improve.",
            },
            {
                "q": "Will I test both web and mobile?",
                "a": "Yes. You will test web applications and Telegram-based flows used by applicants "
                "and the hiring team.",
            },
        ],
    },
]


def seed_jobs(db_path=DB_PATH) -> list[dict]:
    init_db(db_path)
    existing = {job["title"].strip().lower(): job for job in list_jobs(db_path)}
    seeded = []
    for spec in JOBS:
        title = spec["title"]
        current = existing.get(title.lower())
        if current:
            job, err = update_job(
                current["id"],
                db_path=db_path,
                mode="structured",
                fields=spec["fields"],
                title=title,
                is_active=True,
            )
        else:
            job, err = create_job(
                db_path=db_path,
                title=title,
                mode="structured",
                fields=spec["fields"],
                is_active=True,
            )
        if err or not job:
            raise RuntimeError(f"Could not seed {title}: {err}")
        job, err = update_job_faq(
            job["id"],
            db_path=db_path,
            mode="structured",
            fields=spec["faq_fields"],
            items=spec["faq_items"],
        )
        if err or not job:
            raise RuntimeError(f"Could not seed FAQ for {title}: {err}")
        seeded.append(job)
        print(f"seeded #{job['id']} {job['title']} ({len(job['description'])} chars)")
    return seeded


def main() -> None:
    load_env()
    seed_jobs()


if __name__ == "__main__":
    main()
