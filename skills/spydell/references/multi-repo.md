# Working across repositories

Apply this guide when a change affects more than one Git repository, including multi-repository workspaces,
a shared document store, or multiple OpenSpec roots.

## How much process to use

- For an edit in two repositories with no shared contract change, use a one-line repository map and give each SHA in the summary.
- For a shared contract change or a wave with a cross-repository slice, apply all the rules below.

## Initiative home

Keep the `.spydell` set (map, requirements, roadmap) in one repository. Use the shared document store if available,
otherwise the workspace meta-repository or the repository that owns the product. Other repositories only link to it.
Only the lead edits the shared initiative document.

## Repository map

Before regrouping components, distinguish Git history, read access and release cadence. Show the proposed boundaries for one change and one delivery. Independent releases can share a repository. A request for separate repositories requires separate histories. Ask one question only if the remaining interpretations lead to different transfers.

At the start, build a table with repository → role in slice → branch → rules (AGENTS.md, project skills, test command).
Apply each repository's rules only to that repository. Leave repositories outside the map untouched.
Include the [selected scope](entry.md#action-boundaries) in the handoff for each component. Identical change names can belong to different planning roots.

## Cross-repository slice

- Create one change per repository with its own code. Give all changes the same slice ID. Coordinate closure
  through one of these changes or an acceptance document in the initiative home.
- Close the slice only after verifying the integrated result. Individual change checks alone are insufficient.
- Assign one author per repository or file set. Parallel sessions may work in different repositories.

## Contract first

Record the shared contract (API, protobuf, event format) as a contract dependency in the roadmap. Change the provider first,
then the consumer. Use expand–contract if both change in one wave. Include a cross-repository contract or integration test in slice acceptance.

## Git

- Specify the path in every Git command using `git -C <repo> …`.
- Check the working copy and compare with upstream in every mapped repository before editing and before committing.
- Keep commits and PRs separate by repository. Use one branch name per slice and cross-link the PRs.
- Record each repository's SHA and the tested combination of versions in the acceptance document.
- After the wave, perform Git cleanup in each mapped repository following [wave-review.md](wave-review.md).

## Merge and rollout

Record the merge and rollout order for the repositories and compatible version combinations in the slice.
If the order is broken, pause rollout of the next repository.

## Gate checks

Run `openspec status` and `openspec validate --strict` with `--json` in each OpenSpec root in the slice. For a shared store,
add `--store <id>`. The `check.py` utility accepts multiple paths, one per repository.
