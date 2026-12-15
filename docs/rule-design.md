# Rule design guide

Good monitoring rules are explainable. A reviewer should be able to see which
terms matched, which exclusions applied, and why one notice scored higher than
another.

## Start with the decision, not a word list

Write down what action a match should trigger. For example:

- review a possible teaching-service opportunity;
- track software-platform purchases;
- collect award results for later analysis.

Different decisions usually deserve different rules and weights.

## Use fingerprint combinations

Single broad words create noise. Prefer combinations that are distinctive in
procurement notices:

- a topic term plus a procurement term;
- a service term plus a delivery or outcome term;
- a result term plus a subject term.

Use `include_all` when every term must appear. Use `include_any` for synonyms
and alternate phrasing. A rule can contain both: all required concepts must be
present, and at least one synonym from the optional group must match.

## Add exclusions from observed false positives

Do not guess a long exclusion list in advance. Run the monitor, inspect false
positives, and add the smallest exclusion that removes the recurring noise
without hiding relevant notices.

Common exclusion categories include facilities, catering, landscaping,
printing, vehicle services, and unrelated maintenance. Keep exclusions local
to the rule they affect.

## Score for triage, not truth

Weights order the review queue. They do not prove relevance, eligibility, or
commercial value.

A practical pattern is:

- high weight: a distinctive multi-term rule;
- medium weight: a relevant subject rule;
- low weight: a generic result or announcement-type rule.

Use `--min-score` only after inspecting the score distribution. Raising it too
early can silently remove weak but important signals.

## Review misses as well as hits

Periodically run with `--include-unmatched --limit 50` on a source and scan
what the rules missed. Add synonyms or a new rule when a miss represents a
recurring category, not a one-off title.

## Keep private targets out of public examples

Rules can reveal monitoring strategy. Public examples should use generic topic
terms and fictional institutions. Keep real source lists, customer names,
internal thresholds, and research datasets in private configuration files that
are never committed.
