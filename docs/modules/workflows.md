<!-- meta:title Workflows -->
<!-- meta:description Guarded Falcon Fusion Workflows discovery, import, execution, and template generation tools -->
<!-- meta:section modules -->
<!-- meta:link-base /falcon-mcp/ -->
<!-- frontmatter:sidebar order:24 -->

Guarded Falcon Fusion Workflows discovery, import, execution, and template generation tools.

## API Scopes

- `Workflow:read` for discovery, export, execution lookup, and mock execution
- `Workflow:write` for validate, import, enable, disable, and production execution
- `Cases:write` only for workflows that create or update cases after import and enablement
- `NGSIEM:read` and `NGSIEM:write` only for workflows that run NGSIEM searches after import and enablement

In the Falcon console these may appear as Workflow READ and Workflow WRITE.

## Tools

Read-only:

- `falcon_workflows_list_activities`
- `falcon_workflows_list_triggers`
- `falcon_workflows_search_definitions`
- `falcon_workflows_export_definition`
- `falcon_workflows_list_executions`
- `falcon_workflows_get_execution`

Guarded write:

- `falcon_workflows_validate_import`
- `falcon_workflows_import_definition`
- `falcon_workflows_enable_definition`
- `falcon_workflows_disable_definition`

Execution:

- `falcon_workflows_mock_execute`
- `falcon_workflows_execute`

Generators:

- `falcon_workflows_generate_proofpoint_case_creation`
- `falcon_workflows_generate_proofpoint_case_creation_ai`

## Safety Controls

- Validate import is allowed by default and does not persist a workflow.
- Import validates first and imports disabled by default.
- Duplicate workflow names are refused unless `allow_update_existing=true`.
- Enable is refused unless `allow_production_enable=true`.
- Execute is refused unless `allow_execute=true`.
- Production execution is not used by default because `dry_run=true`.
- Generated Proofpoint templates are disabled and require tenant-specific values as inputs.

## Safe Promotion Path

1. Export or generate a workflow definition.
2. Validate the definition with `falcon_workflows_validate_import`.
3. Import the definition disabled with `falcon_workflows_import_definition`.
4. Review the disabled workflow in Falcon Fusion UI.
5. Use Fusion UI Test Mode to validate all branches.
6. Confirm reference set and custom case-field dependencies.
7. Enable with `falcon_workflows_enable_definition` and `allow_production_enable=true`.

## Proofpoint Generator

The Proofpoint generator produces a disabled template and requires tenant-specific
values as explicit inputs:

- `proofpoint_repository`
- `proofpoint_data_connection_id`
- `case_template_id`
- `training_sender_reference_set`
- `assignee_reference_set`

No tenant IDs, workflow IDs, case IDs, event IDs, email addresses, URLs, or real domains are embedded as defaults.

## Charlotte AI Generator

The Charlotte AI-assisted generator also requires `charlotte_ai_activity_id` as an explicit input.
The generated template marks AI output as advisory only, requires analyst final review, and does not add auto-close or remediation actions.

## Rollback

Disable a workflow by ID with `falcon_workflows_disable_definition`.
