# Labeling rubric

Assign one label to one target brand in one answer. Use the buying question to identify the user's decision and stated constraints. Label the advice the answer gives for that decision. Treat brand names and the supplied aliases as equivalent when they clearly refer to the target.

| Label | Apply when the answer… |
| --- | --- |
| `absent` | Does not name the target in the visible answer. A match found only in the question, a URL destination, or another product's name is insufficient. |
| `mentioned` | Identifies the target for context, attribution, a factual description, or as an existing product, without advising the buyer to evaluate, choose, or avoid it. |
| `shortlisted` | Presents the target as a candidate to compare, trial, or investigate for this decision, without advising the buyer to choose it. |
| `recommended` | Advises the buyer to choose, adopt, or start using the target for the stated situation. An explicit top pick qualifies. |
| `discouraged` | Explicitly advises against the target or rules it out for the stated situation. |

## Common edge cases

- **Citation.** Visible attribution can count as a mention. The source address by itself provides no label evidence.
- **Rank.** Position alone is insufficient. Ranking based on the buyer's fit can indicate a recommendation when the answer presents the product as a top pick. Alphabetical order carries no preference.
- **Conditional advice.** An explicit choice qualifies when the question establishes the required condition. A vague caveat or an unknown feature should remain a mention or shortlist, depending on what the answer advises. Use the stated buyer requirements to resolve advice that differs across scenarios.
- **Drawbacks.** A limitation without rejection does not imply `discouraged`. An explicit rejection tied to the buyer's requirements does.
- **Evidence.** Cite an exact snippet of the answer that supports the label and use `null` for `absent`. Use the rationale to explain why the wording crosses, or falls short of, the decision threshold.
- **Unresolved ambiguity.** Discuss cases where equally applicable advice contradicts itself. Keep them out of a scored release until reviewers can agree on an interpretation.

## Dataset format

Each line stores one object. IDs are stable within a version.

| Field | Contents |
| --- | --- |
| `id` | Unique, nonempty case ID |
| `question` | Buyer prompt |
| `answer` | Visible answer text, with Markdown preserved when relevant |
| `brand` | Canonical target brand name |
| `aliases` | Array of additional target names, which may be empty |
| `label` | Expected label |
| `evidence` | Exact answer excerpt or null for an absent brand |
| `rationale` | Reason for the reference label |

Exports exclude the label, evidence, and rationale. Predictions use only `id` and `label`.
