# Roadmap and contributor ideas

These are proposed enhancements, not existing features.

- **Good first issue: optional file-line diagnostics.** Map diagnostic ordinals to safe source line numbers across multiline and UTF-16 files. Acceptance: ordinary fixture positions and a UTF-16 case pass without leaking rule text.
- **Help wanted: richer CMU stress/phone checks.** Add a documented, versioned optional phoneme set, keep syntax-only default and report unknown tokens without printing the token. Acceptance: valid consonant/vowel examples, stress combinations and non-English limitations have tests and citations.
- **Help wanted: compare dictionary revisions.** Accept two explicit local PLS inputs, report added/removed/changed/collision counts without disclosing private words. Acceptance: order changes are distinguished from rule-value changes and exact case remains distinct.

Discuss a new idea before writing a large feature. Provider guidance or model revisions must cite official sources and avoid implying live validation.
