# OpenSpec changes in the contests repository

Read `openspec/project.md` for the stack, invariants and branch conventions.
Run OpenSpec 1.3.1 commands from the repository root. Replace `<id>` with a
verb-led kebab-case change ID and `<capability>` with the affected capability.

## Prepare the proposal

1. Run `openspec list` to check active changes and `openspec list --specs`
   to find existing capabilities. Read the affected specs in `openspec/specs/`.
2. On `feat/<id>--proposal`, run `openspec new change <id>`.
3. Run `openspec status --change <id>` to see which artifacts are ready.
   Use `openspec instructions proposal --change <id>` for the proposal template.
   Use the same command with `design`, `specs` and `tasks` for their templates.

Write the following under `openspec/changes/<id>/`.

| File | Contents |
| --- | --- |
| `proposal.md` | Why the change is needed, its scope and the capabilities it affects. |
| `design.md` | Technical decisions, alternatives and trade-offs. |
| `specs/<capability>/spec.md` | Changes to the requirements for one capability. |
| `tasks.md` | Implementation and verification steps as Markdown checkboxes. |

## Write a spec delta

Use `## ADDED Requirements`, `## MODIFIED Requirements`, `## REMOVED Requirements`
or `## RENAMED Requirements` as appropriate. For a modified requirement, copy
the complete current requirement, including its scenarios, then revise it.
Give each added or modified requirement at least one four-hash scenario.

```markdown
### Requirement: Result per unit
The scorer SHALL refuse a unit result larger than its byte limit.

#### Scenario: Oversized result
- **WHEN** an entry writes a result above the byte limit
- **THEN** the unit fails and the entry gets no score
```

## Approval and implementation

Run `openspec validate <id> --strict` and fix any errors before submitting the
proposal for review. Wait for Fred (@fredestante) to approve it before writing
implementation code. Carry the approved artifacts onto `feat/<id>`.

Follow `tasks.md` and tick each item when verified. Run the repository checks
and `openspec validate <id> --strict`. Sign off every commit and include the
results in the implementation pull request. Fred reviews and merges to `main`.

For a completed change, `openspec archive <id>` applies the deltas to
`openspec/specs/` and moves the change into `openspec/changes/archive/`.
Run `openspec validate --all --strict` and submit the archive through review.
