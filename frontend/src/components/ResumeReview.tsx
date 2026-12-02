import { FileText } from "lucide-react";
import type { Resume } from "../types";

const evidenceLevels: Record<number, string> = {
  1: "Mentioned",
  2: "Applied",
  3: "Applied with a measured result",
};

export default function ResumeReview({ resume }: { resume: Resume }) {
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
          ) : (
            <p className="muted">No catalogue topics detected.</p>
          )}
        </section>
      </div>
    </section>
  );
}
