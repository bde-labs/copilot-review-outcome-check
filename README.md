# copilot-review-outcome-check

Check one saved repository Copilot code-review outcome offline.

[![Checks](https://github.com/bde-labs/copilot-review-outcome-check/actions/workflows/checks.yml/badge.svg)](https://github.com/bde-labs/copilot-review-outcome-check/actions/workflows/checks.yml) ![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue) ![zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen) ![MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/copilot-review-outcome-check copilot-review-outcome-check samples/delta.json
pipx install git+https://github.com/bde-labs/copilot-review-outcome-check
python3 -B -m copilot_review_outcome_check samples/delta.json
```

Run `python3 -B -m copilot_review_outcome_check samples/delta.json` to print:

```text
total_comments_evaluated: 4
total_comments_addressed: 3
severity:
high 1 1
medium 2 2
low 1 0
review_tier:
max 4 3
comment_type:
bug 1 1
custom 2 1
security 1 1
customization:
custom_instruction 2 1
none 2 2
total_merged_no_human_change_request_after_review: 1
total_merged_reviewed_by_copilot: 2
total_merged: 2
```

## What it checks

The command validates review outcome counts, dimensions, and merge bounds in one saved repository record. It prints a concise report on success. Invalid records exit 1; invocation or read errors exit 2.

## Scope and non-goals

The command reads a single local JSON file and makes no network requests. It ignores unrelated usage metrics and does not print repository identifiers.

## Contributing

Issues, fixtures, and pull requests are welcome. Please open issues at https://github.com/bde-labs/copilot-review-outcome-check/issues. Run `bash check` before submitting changes.

Report bugs or request checks at https://github.com/bde-labs/copilot-review-outcome-check/issues. Ask questions and share fixtures at https://github.com/bde-labs/copilot-review-outcome-check/discussions.
