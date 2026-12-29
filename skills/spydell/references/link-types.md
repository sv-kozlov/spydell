# Spydell link types

Set the type in the title of a standard Markdown link.
Enclose the title in double quotes, single quotes or parentheses.

- `spydell:rule` — a mandatory rule or constraint.
- `spydell:req` — a requirement for the outcome. Keep its scenarios.
- `spydell:evid` — an evidence source. Check the content, scope, revision and actual result. A link alone proves no success.
- `spydell:nav` — navigation only. No required condition or essential basis depends on it here.
- `spydell:based_on` — the decision that grounds this item. Include its code and map.
- `spydell:implements`, `spydell:verifies`, `spydell:depends_on` — point to the implemented, checked or prerequisite item.
- `spydell:supersedes`, `spydell:invalidates`, `spydell:contradicts` — identify a replaced item, a withdrawn basis or a conflict. Check the original and the owner's resolution before acting.
- `spydell:evidence_for` marks supporting material. Evidence deferral applies.
- `spydell:related_to` adds optional context. Request the target explicitly as for navigation.

```md
[Rule](path.md#section "spydell:rule")
[Requirement](spec.md#section "spydell:req")
[Evidence](report.md#section "spydell:evid")
[Map](map.md "spydell:nav")
```

Check the target and the applicability of the rule or requirement against the original. A tag neither approves the source nor grants authority. If a required source is unavailable, incomplete or ambiguous, record the gap and withhold any conclusion that depends on it. Do not mark mandatory conditions or essential grounds as navigation or optional evidence.

Link to a section or line range when you need a specific passage. Mark required links at every level. The utility follows chains of `rule` and `req` links even when `nav` or deferred `evid` links point to the same target.

Search follows an ordinary link one hop from the initial selection, including links with unrecognized titles. Beyond that it keeps the address in the text. For older documents, search also recognizes constraint cues before a link or in its label within the same line and table cell, explicit UI links and task dependencies. Use `--path` for an exact lookup.

For `inspect`, check `deferred_evidence`. Before concluding that the evidence supports a claim, open the relevant address or repeat the request with `--include-evidence`. The utility never defers evidence during `verify`, `finish` or a full read.
See [completeness and budget](../../../docs/reader.md#контекст-и-повтор).
