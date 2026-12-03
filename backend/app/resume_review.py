"""Resume reviews use ordinary chat text and server-selected source excerpts."""

import re

from .llm import AIUnavailable, LLMClient, redact_contacts
from .practice import NAMES
from .skill_matching import document_matches

REVIEW_INSTRUCTION = """Review this student's resume for a Java Developer role. Start with two short
plain-text paragraphs about specific strengths and gaps. Then give up to five actionable changes,
one per line starting with "Edit: ". Use only the supplied resume. Do not invent achievements.
The evidence_options list contains possible catalogue mentions with an excerpt and reference.
For excerpts that support the named skill, add a line "Rate: E1 2" using the actual reference.
Use 1 for an explicit mention, 2 for a concrete example, 3 for applied work with a measured result.
Omit unsupported ratings. Return the coaching text directly. Do not output JSON or repeat the excerpts."""


def evidence_options(source: str) -> dict:
    options = {}
    seen = {}
    # Keep wrapped PDF lines together. Offer separate project examples for a repeated skill.
    for passage in re.split(r"\n[ \t]*\n|(?<=[.!?])\s+|\n(?=[ \t]*[•▪])", source):
        for match in document_matches(" ".join(passage.split()), NAMES):
            quotes = seen.setdefault(match.skill_id, set())
            if len(quotes) >= 3 or match.evidence in quotes:
                continue
            quotes.add(match.evidence)
            # The matcher works on flattened whitespace. Recover the original redacted span.
            pattern = r"\s+".join(re.escape(word) for word in match.evidence.split())
            quote = re.search(pattern, passage).group()
            options[f"E{len(options) + 1}"] = {
                "skill_id": match.skill_id,
                "name": NAMES[match.skill_id],
                "evidence": quote,
            }
    return options


def parse_review(content: str, options: dict) -> dict:
    paragraphs, edits = [], []
    skills = {}
    omitted = 0
    section = "summary"
    for raw in content.splitlines():
        line = re.sub(r"^(?:[-*•]|\d+[.)])\s+", "", raw.strip()).replace("**", "")
        heading = line.strip("#: ").casefold()
        if heading in {"summary", "suggested edits", "skill ratings", "ratings"}:
            section = heading
            continue
        label, separator, value = line.partition(":")
        if separator and label.casefold() == "rate":
            rating = re.fullmatch(r"(E[0-9]{1,3})\s+([123])", value.strip(), re.I)
            option = options.get(rating[1].upper()) if rating else None
            if not option:
                omitted += 1
                continue
            level = int(rating[2])
            key = option["skill_id"]
            if key not in skills or level > skills[key]["level"]:
                skills[key] = {**option, "level": level}
        elif separator and label.casefold() == "edit" and value.strip():
            edits.append(value.strip())
        elif section == "suggested edits" and line:
            edits.append(line)
        else:
            paragraphs.append(line)
    summary = re.sub(r"\n{3,}", "\n\n", "\n".join(paragraphs)).strip()
    if not summary and not edits:
        raise AIUnavailable("The model returned no written resume feedback. Retry the review.")
    return {
        "summary": summary,
        "suggestions": edits[:5],
        "skills": list(skills.values()),
        "omitted_skill_matches": omitted,
    }


def generate_review(llm: LLMClient, text: str):
    source = redact_contacts(text)
    options = evidence_options(source)
    content, usage = llm.chat(REVIEW_INSTRUCTION, {"resume": source, "evidence_options": options})
    return parse_review(content, options), usage


if __name__ == "__main__":
    # Exercise the container's actual provider configuration with a synthetic resume.
    from .config import Settings

    settings = Settings()
    try:
        review, _ = generate_review(
            LLMClient(settings),
            "Student project: implemented a Java service and used SQL joins to build reports.",
        )
    except AIUnavailable as error:
        raise SystemExit(str(error)) from None
    print(
        f"Received resume feedback from {settings.openrouter_model}. Verified skill ratings: {len(review['skills'])}."
    )
