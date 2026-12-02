import { FileText } from "lucide-react";
import type { Resume } from "../types";
import { Button } from "./ui";

const evidenceLevels: Record<number, string> = {
  1: "Mentioned",
  2: "Applied",
  3: "Applied with a measured result",
};

export default function ResumeReview({
  resume,
  onRetryEvidence,
  busy,
}: {
  resume: Resume;
  onRetryEvidence: () => void;
  busy: boolean;
}) {
  const review = resume.review;
  if (!review) return null;
  return (
    <section
      className="panel resume-review"
      id="resume-review"
      tabIndex={-1}
      aria-labelledby="review-title"
    >
      <header className="review-header">
        <h2 id="review-title">AI resume review</h2>
        <span>
          <FileText size={16} aria-hidden="true" />
          {resume.filename}
        </span>
      </header>
      <section className="review-overview">
        <h3>Summary</h3>
        <p>{review.summary}</p>
      </section>
      <div className="review-columns">
        {review.suggestions.length > 0 && (
          <section>
            <h3>Suggested edits</h3>
            <ol className="review-edits">
              {review.suggestions.map((suggestion, index) => (
                <li key={index}>{suggestion}</li>
              ))}
            </ol>
          </section>
        )}
        <section>
          <h3>Evidence for Java Developer topics</h3>
          {review.skills.length > 0 ? (
            <ul className="review-evidence">
              {review.skills.map((skill) => (
                <li key={skill.skill_id}>
                  <div>
                    <strong>{skill.name}</strong>
                    <span className={skill.level > 1 ? "applied" : ""}>
                      {evidenceLevels[skill.level]}
                    </span>
                  </div>
                  <blockquote>{skill.evidence}</blockquote>
                </li>
              ))}
            </ul>
          ) : review.omitted_skill_matches ? (
            <>
              <p className="muted">
                None of the AI’s suggested skill matches could be verified
                against this resume. No skill ratings were saved.
              </p>
              <Button
                variant="secondary"
                disabled={busy}
                onClick={onRetryEvidence}
              >
                Retry AI review
              </Button>
            </>
          ) : (
            <p className="muted">No catalogue topics detected.</p>
          )}
          {review.skills.length > 0 && !!review.omitted_skill_matches && (
            <p className="muted">
              Additional matches were omitted because their skill IDs or quotes
              could not be verified.
            </p>
          )}
        </section>
      </div>
    </section>
  );
}
