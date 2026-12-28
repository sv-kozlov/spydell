# Revising documents

Follow the [specification language guide](language.md) for terminology and wording.

## Impact of a decision

For a package, check `spydell check action --action update --change NAME`. Compare the previous revision
with the agreed decision. Trace changes in condition, outcome, constraint, or version from the decision
through requirements and scenarios, design, QA plan, tasks, matrix, and evidence. Headings, test names,
and status marks can match even when meaning differs. For example, a test of a local write cannot confirm
a new promise to receive a server response. If code diverges without agreement, record a defect or bring
the changed product choice to the owner. Preserve the original requirement.

For journey changes, check [CJM currency](journeys.md#актуальность-при-изменениях).

Update only affected documents within the assignment. For MODIFIED, retain the entire updated block,
including the other scenarios. For REMOVED, include the reason and transition. For RENAMED, give both names.
Leave code and verification history intact. Distinguish the CLI's actual status marks from the need to
[recheck results](verification.md). For a preview, show the proposed diff without writing.

To change an existing task, requirement, or check and its links, use MCP `execute` with
`operation=resource_edit`. Pass `change` and `resource` in `arguments`. Set `resource.mode` to
`read`, then `update` with the returned revision following the
[utility format](../../../docs/reader.md#изменение-существующей-записи). Reread the entry on conflict.

## Moving documents and updating links

1. Before moving anything, save the original snapshot and run
   `spydell check incoming --change NAME --path REL` in the selected project, where REL is relative to the planning root.
   Repeat `--path` for the other objects. Check search scope, omissions, and each item against the source version,
   location, and section. Spot-check additional documents, code, tests, and other link forms at known locations.
   Show areas left unchecked.
2. Match candidates by subject and conditions. For a missing object, group all links by root, old path, and version.
   When ambiguous, show the paths and differences and ask one question under the [shared interview rules](dialogue.md).
   Leave disputed links unchanged until answered. Verify each section match separately.
3. For an assigned move, recheck the sources against the preview. Fix unambiguous links only in authorized working
   documents. Preserve the remaining text and recalculate relative paths from each location, including outgoing links
   in the moved document. For a preview, stop before writing.
4. Repeat the check for the old and new paths. Compare all original link locations with their final targets and
   section conditions. Identify remaining breaks and inaccessible locations. Linking to the top of a file cannot
   replace a missing section. If a mandatory condition is lost, you must stop the [requirements transfer](finish.md).
5. If the subject, wording of obligations, applicable rules, dependency targets, implementation versions, and
   scope of evidence demonstrably match, retain approvals and the original verified version without a rerun.
   For a changed or unknown relationship, identify the gap and recheck only dependent conclusions.
   The same relative path in a different directory can lead to a different contract.
