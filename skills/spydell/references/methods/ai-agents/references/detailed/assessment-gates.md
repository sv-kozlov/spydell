Read this when the project’s AGENTS.md or a request enables the detailed level, when the lead delegates a task marked “read the detailed level”, or when the same gate fails twice.

# Agent suitability gates

The following conditions favor using an agent.

- The process runs often enough to justify setup and maintenance.
- The task can be formalized and has clear boundaries and a clear completion criterion.
- Input data is available, its origin is known and its format is stable enough.
- The environment is observable and provides unambiguous feedback.
- An external tool or independent method can verify the result quickly.
- The cost of an error is bounded.
- Actions are reversible and repeatable without additional harm.
- Exceptions can be detected and handed off safely to a human.
- Gains persist after accounting for verification, retries, integration and maintenance.

The case for an agent weakens when the criterion for correctness is implicit, data conflicts, the environment changes rapidly, the task is unique, the horizon is long, priorities conflict, errors are silent or irreversible, or verification entails repeating all the work.
