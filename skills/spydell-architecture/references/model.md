# Model and tools

Projects without their own format can use the local Arch 0.4 extension marked EXT 2. Copy the [example](../assets/model.arch) into a dedicated project directory and replace the sample paths. Give each model its own generated directory. Pin tool versions for reproducibility. Run these commands from the skill directory with MODEL set to the absolute path of the model copy.

```sh
python3 scripts/generate.py --model "$MODEL" --map
python3 scripts/generate.py --model "$MODEL" --context backend/src/domain.py
python3 scripts/generate.py --model "$MODEL"
python3 scripts/generate.py --model "$MODEL" --check
likec4 validate --json "$(dirname "$MODEL")/generated/likec4"
likec4 mcp "$(dirname "$MODEL")/generated/likec4" --stdio --read-only
```

The first two commands read the model without writing files. Generation requires Python 3.10+. The drift check compares the contents of generated with the expected output. It does not read the code. Give standard micsh/arch the generated/architecture/arch directory in the project copy. On macOS, use the explicit path to the micsh/arch executable. The system arch command serves a different purpose.

## Reading EXT 2

- PROJECT defines ROOT relative to the project root. GROUP extends file selection through INCLUDE, ALLOW permits relationships between groups, and FORBID_SYMBOL bans symbols. EXCLUDE specifies exceptions. Check them against the actual files.
- CONT defines a scope, PROJECT_REF, and a relative PATH. KIND takes app, service, store, or method. VIEWS lists scopes for detailed diagrams.
- MOD defines the main FILE, additional FILES, responsibility BND, and check group CHECK. For a single group of files in one directory, use DIRECTORY at the CONT level. Standard Arch retains either FILE or FILES.
- DEP denotes an allowed import within one project. CALL denotes a call. Both the graphical view and standard Arch lose this distinction, so reconstructing the model from either yields an incomplete result.
- RULE defines no_dependency between scopes within a project or no_import_from for exact external module names. PACKAGES groups names. Separate list items with semicolons and indent by two spaces per level. For a boundary that cannot be checked, specify boundary, MODULE, CONSTRAINT, and DEFER with a reason.
- single_slot describes a pair of routes, HOLD and REQUEST, and the expected ON_BUSY response. The http-checks.json file passes parameters to the project test. Implementation depends on the handler.
- To check service relationships, set SERVICES on the containers, define one MOD with CHECK compose in a scope with PROJECT_REF -, and add one no_dependency rule with BROWSER_HOSTS. FROM identifies the client source scope and TO identifies the service the client must never call. See [boundary checks](verification.md) for a sample configuration and adapter limitations.

Choose the least detailed C4 level that serves the diagram's purpose. Overview and detail views of generated scopes do not establish that each scope deploys independently. Show dynamic scenarios, external actors, and deployment separately when supported by evidence.
