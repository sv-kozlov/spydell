# Spydell Critic artifacts

## When a Spydell document set exists

- Read `map.md` and only the target files relevant to the critique.
- Create or update `critique.md` alongside them.
- When leading, add one line with a link and a brief conclusion to the “Specialist assessments” section of `map.md`. Preserve the overall verdict. When embedded, return the line to the lead and leave `map.md` unchanged.

## When no document set exists

Choose `docs/.spydell/<project-slug>/`, `doc/.spydell/<project-slug>/`, or `.spydell/<project-slug>/` following the [shared Spydell placement rule](../../spydell/references/artifacts.md#location). Never create `spydell/` without the leading dot.

Create the minimum set.
- In `map.md`, record the purpose, scope, source link, unknowns, and critique conclusion.
- Use `critique.md` for the canonical analysis.

If you conducted research, record findings and sources in `research.md`. When embedded, use the lead's file. Omit empty supporting files.
