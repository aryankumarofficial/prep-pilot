"""Document evidence and practice priorities for the Java Developer catalogue."""

from sqlalchemy import select

from .catalogue import CATALOGUE
from .evidence import skill_summary
from .models import JobDescription, Resume, Roadmap

NAMES = {row[0]: row[1] for row in CATALOGUE}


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
        {item["skill_id"]: item["level"] for item in resume.review["skills"]}
        if resume and resume.review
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
