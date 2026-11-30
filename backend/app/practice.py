"""Document evidence and practice priorities for the Java Developer catalogue."""

import re

from sqlalchemy import select

from .catalogue import CATALOGUE
from .evidence import skill_summary
from .llm import redact_contacts
from .models import JobDescription, Resume, Roadmap
from .skill_matching import ALIASES, document_matches

ACTION = re.compile(
    r"\b(built|created|implemented|designed|developed|tested|deployed|maintained|"
    r"optimized|optimised|reduced|improved|automated|migrated|debugged|integrated|led|shipped)\b",
    re.I,
)
MEASURE = re.compile(
    r"\b\d+(?:[.,]\d+)*\s*(?:%|(?:milliseconds|ms|seconds|hours|users|requests|records|tests|endpoints)\b)",
    re.I,
)
NAMES = {row[0]: row[1] for row in CATALOGUE}


def review_resume(text):
    """Keep the strongest observed line per topic. Levels describe writing evidence only."""
    strongest = {}
    applied = []
    quantified = []
    clean = re.sub(r"https?://\S+", "", redact_contacts(text))
    for line in re.split(r"\n+|(?<=[.!?])\s+", clean):
        action = ACTION.search(line)
        metric = MEASURE.search(line)
        if action:
            applied.append(line.strip()[:240])
            if metric:
                quantified.append(line.strip()[:240])
        for match in document_matches(line, set(ALIASES)):
            level = 1 + int(bool(action)) + int(bool(action and metric))
            if level > strongest.get(match.skill_id, {}).get("level", 0):
                strongest[match.skill_id] = {
                    "skill_id": match.skill_id,
                    "name": NAMES[match.skill_id],
                    "level": level,
                    "evidence": line.strip() if len(line.strip()) <= 500 else match.evidence,
                }
    suggestions = []
    if not strongest:
        suggestions.append(
            "If relevant to your target role, name the catalogue technologies you actually used."
        )
    mentions = [item["name"] for item in strongest.values() if item["level"] == 1]
    if mentions:
        suggestions.append(f"Show how you used {mentions[0]} in a project or internship bullet.")
    if not applied:
        suggestions.append("Describe one feature you personally built, tested or improved.")
    elif not quantified:
        suggestions.append(
            "Add a verifiable result or scale to an accomplishment, such as latency or users served."
        )
    return {
        "skills": list(strongest.values()),
        "action_lines": len(applied),
        "measured_lines": len(quantified),
        "example": next(iter(quantified or applied), None),
        "suggestions": suggestions,
    }


def practice_priorities(db, user_id, job=None, focus=None):
    if job is None:
        job = db.scalar(
            select(JobDescription)
            .join(Roadmap, Roadmap.job_description_id == JobDescription.id)
            .where(Roadmap.user_id == user_id, JobDescription.user_id == user_id)
        )
    resumes = select(Resume).where(Resume.user_id == user_id)
    if job and job.resume_id:
        resumes = resumes.where(Resume.id == job.resume_id)
    resume = db.scalar(resumes.order_by(Resume.created_at.desc(), Resume.id).limit(1))
    levels = (
        {item["skill_id"]: item["level"] for item in review_resume(resume.extracted_text)["skills"]}
        if resume
        else {}
    )
    required = (
        {item["skill_id"] for item in (job.analysis or {}).get("required_skills", [])} if job else set()
    )
    priorities = {}
    for skill in skill_summary(db, user_id):
        key = skill["id"]
        # Unverified mentions deserve more probing than detailed examples.
        document_weight = {1: 24, 2: 16, 3: 8}.get(levels.get(key), 0)
        gap = 50 if skill["score"] is None else 100 - skill["score"]
        priorities[key] = gap + document_weight + 35 * (key in required) + 200 * (key == focus)
    return priorities, levels
