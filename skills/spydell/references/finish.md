# Finishing a change

## Synchronization

The lead establishes separate assignments for applying changes to the main specs and for
[archiving](#archiving). Permission to sync grants no permission to archive.
If assigned verification only, return an assessment without writing.
Within the same planning scope, keep the selected `--store` for commands that support it.

1. Before any write, run `spydell check action --action finish --change NAME --build BUILD` with the actual build.
   If the build is unknown, omit `--build` and record the gap. If `openspec/priorities.md` exists,
   check [project acceptance](../../../docs/reader.md#project-acceptance). Use the project rules
   and archive actions in the Spydell response. Request raw OpenSpec JSON for diagnostics.
   Check the schema, root, completeness of records,
   readiness, actual [acceptance](verification.md), baseline and permissions. If a mandatory item is missing,
   a conflict exists, a list is unavailable or a warning reports open tasks, keep the package active.
2. Use `openspec status --change NAME --json` to check `planningHome.root`, the package path
   and `artifactPaths.specs.existingOutputPaths`. For deltas, read
   `openspec instructions specs --change NAME --json`. For each capability, preserve the original
   revision or confirmed absence, full path and expected outcome. Check [links](reconcile.md)
   from their future locations. Loss of a required table blocks the transfer until the text or a link
   to a stable source is clarified. Distinguish references provided for historical context.
3. Show the entire diff before writing. Match renames, removals, complete replacements and additions
   by exact name. Preserve unaffected blocks and a single Requirements section. For a new capability,
   carry over Purpose. Stop if the baseline is unknown, an overlap is ambiguous or the last requirement
   would be removed without a schema-defined way to retire the capability.
4. Recheck the current revision against the original and expected revisions for every capability. If it fully
   matches the expected result, skip the repeated transfer. Stop on partial application or unrelated changes
   and show the diff. If a transfer is still needed, obtain an assignment for it before any write.
5. If assigned both actions, proceed to the combined operation below. For synchronization alone, apply
   only the changes shown to the main files using the agent's editing tools without relying
   on generated skills. Keep the change active. Check the full result, links and change list.

Run `openspec validate NAME --type change --strict --json` before moving the change and
`openspec validate CAPABILITY --type spec --strict --json` for each full main spec path
after the transfer. When names coincide, keep both checks with explicit types.

## Archiving

First perform the [transfer checks](#synchronization). If authorized only to archive and deltas remain
unsynced, show the expected changes and request consent to sync. Preserve both areas until the reply.

- For an authorized combined operation on an unchanged baseline, run `openspec archive NAME`
  with standard checks and confirmations.
- After confirming a full sync, use `openspec archive NAME --skip-specs`.
  This mode also applies when `skip_specs: true` is permitted and there are no deltas. For a standalone
  `spydell-design`, check for dated final approval. It confirms the design only.

After the operation, check history, the presence of exactly one archive, the absence of an active duplicate in
`openspec list --json`, final main files, strict validation and evidence locations.
Report additions, modifications, removals, renames, remaining discrepancies and paths separately.

After an interruption, reread the active area, archive and entire baseline, including uncommitted changes, before retrying.
Compare them with the saved snapshot and expected revision. Skip a completed operation. On partial
transfer, duplicate copies, an unknown outcome or lost links, stop, show the actual state
and agree on recovery. Retry only after ruling out double application and rechecking
permissions and conditions for the remaining operation.
