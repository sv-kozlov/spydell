# Product requirements document

[Choose a method](../methods/index.md)

The project uses a PRD, or you need to extract requirements from an existing PRD.

Connect the problem, user, and observable goal to the scope of the first delivery. For each story, specify success and failure, a metric with its baseline, risks, and open decisions. For AI, specify acceptable errors, a fallback, and how to test on known examples. Use existing project identifiers.

**Check.** Trace one story from the goal to verification and back. Manually check version changes, missing links, and ambiguous wording. Use the numerical completeness score as a clue to gaps. When OpenSpec is present, link requirements to the current specification and keep a single source of truth.

## PRD resources

[Discovery questions](prd/references/discovery-question-bank.md) · [Template](prd/references/prd-template.md) · [Stories and metrics](prd/references/user-stories-and-metrics.md). Use only applicable sections. The weights and thresholds in the original examples do not determine project readiness.

## Local tools

From the `prd/` directory next to this file, run these scripts with `python3`. OpenSpec works without any of them. Choose a new output path. Check assigned IDs against existing ones before transferring them to the project.

| Task | Arguments after python3 |
|---|---|
| Validate structure | `scripts/validate-prd.py input.md` |
| Find weak sections | `scripts/score-prd.py input.md` |
| Collect questions | `scripts/extract-open-questions.py input.md` |
| Extract a section | `scripts/extract-prd-section.py input.md --section scope` |
| Condense context | `scripts/prd-context-pack.py input.md` |
| Suggest IDs | `scripts/assign-prd-ids.py input.md` |
| Trace links | `scripts/build-traceability-matrix.py input.md` |
| Compare versions | `scripts/compare-prd-versions.py old.md new.md` |
| Export stories | `scripts/prd-to-backlog.py input.md -o stories.csv` |

Run `python3 tests/test_prd_scripts.py` for regression checks. Parsing depends on Markdown structure. Compare extracted stories and criteria with the original, especially when headings are nonstandard.

See [examples and counterexamples](examples/prd.md) from the source materials. Check assumptions and library versions against the project.
