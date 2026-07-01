"""
Falcon Workflows module for Falcon MCP Server.

This module provides read-only workflow discovery/export helpers and guarded
write/execution helpers for Falcon Fusion Workflows.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any

from mcp.server import FastMCP
from mcp.server.fastmcp.resources import TextResource
from mcp.types import ToolAnnotations
from pydantic import AnyUrl
from pydantic import Field
from pydantic.fields import FieldInfo

from falcon_mcp.common.errors import _format_error_response
from falcon_mcp.common.logging import get_logger
from falcon_mcp.common.utils import prepare_api_parameters
from falcon_mcp.modules.base import BaseModule

logger = get_logger(__name__)

MUTATING_ANNOTATIONS = ToolAnnotations(
    readOnlyHint=False,
    destructiveHint=False,
    idempotentHint=False,
    openWorldHint=True,
)

EXECUTION_ANNOTATIONS = ToolAnnotations(
    readOnlyHint=False,
    destructiveHint=True,
    idempotentHint=False,
    openWorldHint=True,
)

PROOFPOINT_WORKFLOW_NAME = "Proofpoint - Case Creation"
PROOFPOINT_AI_WORKFLOW_NAME = "Proofpoint - Case Creation AI"
WORKFLOW_FILTER_DOCUMENTATION = """
Falcon Workflows list/search tools accept Falcon Query Language (FQL) filter
strings supported by the corresponding Workflows API endpoint.

Common examples:

- name:'Workflow Name'
- id:'workflow-definition-id'
- enabled:true
- created_by:'user-name-placeholder'

Use narrow filters and pagination when exploring large tenants.
"""


class WorkflowsModule(BaseModule):
    """Falcon Fusion Workflows module.

    Required API Scopes:
    - Workflow READ for list/export/execution lookup/mock execution
    - Workflow WRITE for validate/import/enable/disable/execute
    - Case and NGSIEM scopes are required only for generated workflows that
      create cases or run NGSIEM queries after they are imported and enabled.
    """

    def register_tools(self, server: FastMCP) -> None:
        self._add_tool(server=server, method=self.list_activities, name="workflows_list_activities")
        self._add_tool(server=server, method=self.list_triggers, name="workflows_list_triggers")
        self._add_tool(
            server=server,
            method=self.search_definitions,
            name="workflows_search_definitions",
        )
        self._add_tool(
            server=server,
            method=self.export_definition,
            name="workflows_export_definition",
        )
        self._add_tool(
            server=server,
            method=self.list_executions,
            name="workflows_list_executions",
        )
        self._add_tool(
            server=server,
            method=self.get_execution,
            name="workflows_get_execution",
        )
        self._add_tool(
            server=server,
            method=self.validate_import,
            name="workflows_validate_import",
            annotations=MUTATING_ANNOTATIONS,
        )
        self._add_tool(
            server=server,
            method=self.import_definition,
            name="workflows_import_definition",
            annotations=MUTATING_ANNOTATIONS,
        )
        self._add_tool(
            server=server,
            method=self.enable_definition,
            name="workflows_enable_definition",
            annotations=MUTATING_ANNOTATIONS,
        )
        self._add_tool(
            server=server,
            method=self.disable_definition,
            name="workflows_disable_definition",
            annotations=MUTATING_ANNOTATIONS,
        )
        self._add_tool(
            server=server,
            method=self.mock_execute,
            name="workflows_mock_execute",
            annotations=MUTATING_ANNOTATIONS,
        )
        self._add_tool(
            server=server,
            method=self.execute,
            name="workflows_execute",
            annotations=EXECUTION_ANNOTATIONS,
        )
        self._add_tool(
            server=server,
            method=self.generate_proofpoint_case_creation,
            name="workflows_generate_proofpoint_case_creation",
        )
        self._add_tool(
            server=server,
            method=self.generate_proofpoint_case_creation_ai,
            name="workflows_generate_proofpoint_case_creation_ai",
        )

    def register_resources(self, server: FastMCP) -> None:
        resource = TextResource(
            uri=AnyUrl("falcon://workflows/filter/fql-guide"),
            name="falcon_workflows_filter_fql_guide",
            description="Contains the guide for Workflows API filter parameters.",
            text=WORKFLOW_FILTER_DOCUMENTATION,
        )
        self._add_resource(server, resource)

    def list_activities(
        self,
        limit: int = Field(default=100, ge=1, le=500),
        offset: int = Field(default=0, ge=0),
        filter: str | None = Field(default=None),
        sort: str | None = Field(default=None),
    ) -> dict[str, Any]:
        """List available Falcon Fusion workflow activities."""
        return self._request(
            "GET",
            "/workflows/combined/activities/v1",
            query={"limit": limit, "offset": offset, "filter": filter, "sort": sort},
            operation="workflows_list_activities",
        )

    def list_triggers(
        self,
        limit: int = Field(default=100, ge=1, le=500),
        offset: int = Field(default=0, ge=0),
        filter: str | None = Field(default=None),
        sort: str | None = Field(default=None),
    ) -> dict[str, Any]:
        """List available Falcon Fusion workflow triggers."""
        return self._request(
            "GET",
            "/workflows/combined/triggers/v1",
            query={"limit": limit, "offset": offset, "filter": filter, "sort": sort},
            operation="workflows_list_triggers",
        )

    def search_definitions(
        self,
        limit: int = Field(default=100, ge=1, le=500),
        offset: int = Field(default=0, ge=0),
        filter: str | None = Field(default=None),
        sort: str | None = Field(default=None),
    ) -> dict[str, Any]:
        """Search Falcon Fusion workflow definitions."""
        return self._request(
            "GET",
            "/workflows/combined/definitions/v1",
            query={"limit": limit, "offset": offset, "filter": filter, "sort": sort},
            operation="workflows_search_definitions",
        )

    def export_definition(
        self,
        definition_id: str = Field(description="Workflow definition ID to export."),
    ) -> dict[str, Any]:
        """Export a Falcon Fusion workflow definition by ID."""
        return self._request(
            "GET",
            "/workflows/entities/definitions/export/v1",
            query={"id": definition_id},
            accept="application/yaml",
            operation="workflows_export_definition",
        )

    def list_executions(
        self,
        limit: int = Field(default=100, ge=1, le=500),
        offset: int = Field(default=0, ge=0),
        filter: str | None = Field(default=None),
        sort: str | None = Field(default=None),
    ) -> dict[str, Any]:
        """List Falcon Fusion workflow executions."""
        return self._request(
            "GET",
            "/workflows/entities/executions/v1",
            query={"limit": limit, "offset": offset, "filter": filter, "sort": sort},
            operation="workflows_list_executions",
        )

    def get_execution(
        self,
        execution_id: str = Field(description="Workflow execution ID to retrieve."),
    ) -> dict[str, Any]:
        """Get workflow execution details."""
        return self._request(
            "GET",
            "/workflows/entities/executions/v1",
            query={"ids": execution_id},
            operation="workflows_get_execution",
        )

    def validate_import(
        self,
        workflow_definition: str | dict[str, Any] = Field(
            description="Workflow definition content to validate.",
        ),
        name: str | None = Field(default=None),
    ) -> dict[str, Any]:
        """Validate workflow import content without persisting it."""
        content = self._workflow_content(workflow_definition)
        result = self._multipart_import(
            content=content,
            query={"validate_only": "true", "name": name},
            operation="workflows_validate_import",
        )
        result["validated_only"] = True
        result["valid"] = not bool(result.get("errors"))
        return result

    def import_definition(
        self,
        workflow_definition: str | dict[str, Any] = Field(
            description="Workflow definition content to import.",
        ),
        name: str = Field(description="Workflow name for import or update."),
        disabled: bool = Field(
            default=True,
            description="Import disabled by default. Set false only with explicit review.",
        ),
        allow_update_existing: bool = Field(
            default=False,
            description="Allow updating an existing workflow with the same name.",
        ),
    ) -> dict[str, Any]:
        """Import a workflow after validation; imports disabled by default."""
        disabled_value = bool(self._field_value(disabled))
        allow_update = bool(self._field_value(allow_update_existing))
        existing = self._duplicate_workflow_by_name(name)
        if existing and not allow_update:
            return {
                "refused": True,
                "reason": (
                    "A workflow with the same name already exists. Pass "
                    "allow_update_existing=true to update it, or choose a new name."
                ),
                "existing_match": existing,
            }

        content = self._workflow_content(workflow_definition)
        validation = self.validate_import(workflow_definition=content, name=name)
        if not validation.get("valid"):
            return {
                "refused": True,
                "reason": "Workflow import validation failed.",
                "validation": validation,
            }

        result = self._multipart_import(
            content=content,
            query={
                "name": name,
                "enabled": str(not disabled_value).lower(),
                "update": str(allow_update).lower(),
            },
            operation="workflows_import_definition",
        )
        result["imported_disabled_by_default"] = disabled_value
        result["validation"] = validation
        return result

    def enable_definition(
        self,
        definition_id: str = Field(description="Workflow definition ID to enable."),
        allow_production_enable: bool = Field(
            default=False,
            description="Must be true to enable a workflow.",
        ),
    ) -> dict[str, Any]:
        """Enable a workflow only after explicit production approval."""
        if not bool(self._field_value(allow_production_enable)):
            return {
                "refused": True,
                "reason": (
                    "Refusing to enable a production workflow without "
                    "allow_production_enable=true."
                ),
                "definition_id": definition_id,
            }
        return self._set_definition_enabled(definition_id, True)

    def disable_definition(
        self,
        definition_id: str = Field(description="Workflow definition ID to disable."),
    ) -> dict[str, Any]:
        """Disable a workflow definition by ID."""
        return self._set_definition_enabled(definition_id, False)

    def mock_execute(
        self,
        definition_id: str = Field(description="Workflow definition ID to test."),
        inputs: dict[str, Any] | None = Field(default=None),
        sample_payload: dict[str, Any] | None = Field(default=None),
        name: str | None = Field(default=None),
    ) -> dict[str, Any]:
        """Run a workflow mock execution where Falcon supports it."""
        safe_inputs = self._none_if_field(inputs)
        safe_sample_payload = self._none_if_field(sample_payload)
        safe_name = self._none_if_field(name)
        result = self._request(
            "POST",
            "/workflows/entities/mock-executions/v1",
            query={"definition_id": definition_id, "name": safe_name},
            payload=safe_inputs or safe_sample_payload or {},
            operation="workflows_mock_execute",
        )
        result["mock_execution"] = True
        result["actual_execution"] = False
        return result

    def execute(
        self,
        definition_id: str = Field(description="Workflow definition ID to execute."),
        inputs: dict[str, Any] | None = Field(default=None),
        allow_execute: bool = Field(
            default=False,
            description="Must be true to execute a workflow.",
        ),
        dry_run: bool = Field(
            default=True,
            description="When true, uses mock execution instead of production execution.",
        ),
    ) -> dict[str, Any]:
        """Execute a workflow only with explicit approval; dry run defaults on."""
        allow_execute_value = bool(self._field_value(allow_execute))
        dry_run_value = bool(self._field_value(dry_run))
        if not allow_execute_value:
            return {
                "refused": True,
                "reason": "Refusing workflow execution without allow_execute=true.",
                "definition_id": definition_id,
                "dry_run": dry_run_value,
                "actual_execution": False,
            }
        safe_inputs = self._none_if_field(inputs)
        if dry_run_value:
            result = self.mock_execute(definition_id=definition_id, inputs=safe_inputs or {})
            result["dry_run"] = True
            return result
        result = self._request(
            "POST",
            "/workflows/entities/executions/v1",
            payload={"id": definition_id, "inputs": safe_inputs or {}},
            operation="workflows_execute",
        )
        result["actual_execution"] = True
        result["dry_run"] = False
        return result

    def generate_proofpoint_case_creation(
        self,
        proofpoint_repository: str = Field(
            description="Tenant-specific NGSIEM repository or view name for Proofpoint events.",
        ),
        proofpoint_data_connection_id: str = Field(
            description="Tenant-specific Proofpoint data connection ID.",
        ),
        case_template_id: str = Field(
            description="Tenant-specific case template ID for created cases.",
        ),
        training_sender_reference_set: str = Field(
            default="pp_training_sender_domains",
            description="Reference set containing training sender domains.",
        ),
        assignee_reference_set: str = Field(
            default="pp_assignee",
            description="Reference set containing assignee mappings.",
        ),
        workflow_name: str = Field(default=PROOFPOINT_WORKFLOW_NAME),
    ) -> dict[str, Any]:
        """Generate a disabled Proofpoint case-creation workflow template."""
        definition = self._proofpoint_template(
            workflow_name=self._field_value(workflow_name),
            proofpoint_repository=proofpoint_repository,
            proofpoint_data_connection_id=proofpoint_data_connection_id,
            case_template_id=case_template_id,
            training_sender_reference_set=self._field_value(training_sender_reference_set),
            assignee_reference_set=self._field_value(assignee_reference_set),
            include_ai=False,
        )
        return {
            "output_only": True,
            "format": "application/json",
            "definition": definition,
            "content": json.dumps(definition, indent=2, sort_keys=True),
            "never_enabled_automatically": True,
            "requires_ui_test_mode": True,
            "required_tenant_inputs": [
                "proofpoint_repository",
                "proofpoint_data_connection_id",
                "case_template_id",
            ],
        }

    def generate_proofpoint_case_creation_ai(
        self,
        proofpoint_repository: str = Field(
            description="Tenant-specific NGSIEM repository or view name for Proofpoint events.",
        ),
        proofpoint_data_connection_id: str = Field(
            description="Tenant-specific Proofpoint data connection ID.",
        ),
        case_template_id: str = Field(
            description="Tenant-specific case template ID for created cases.",
        ),
        charlotte_ai_activity_id: str = Field(
            description="Tenant-supported Charlotte AI LLM workflow activity ID.",
        ),
        training_sender_reference_set: str = Field(default="pp_training_sender_domains"),
        assignee_reference_set: str = Field(default="pp_assignee"),
        workflow_name: str = Field(default=PROOFPOINT_AI_WORKFLOW_NAME),
    ) -> dict[str, Any]:
        """Generate a disabled Charlotte AI-assisted Proofpoint workflow template."""
        definition = self._proofpoint_template(
            workflow_name=self._field_value(workflow_name),
            proofpoint_repository=proofpoint_repository,
            proofpoint_data_connection_id=proofpoint_data_connection_id,
            case_template_id=case_template_id,
            training_sender_reference_set=self._field_value(training_sender_reference_set),
            assignee_reference_set=self._field_value(assignee_reference_set),
            include_ai=True,
            charlotte_ai_activity_id=charlotte_ai_activity_id,
        )
        return {
            "output_only": True,
            "format": "application/json",
            "definition": definition,
            "content": json.dumps(definition, indent=2, sort_keys=True),
            "never_enabled_automatically": True,
            "requires_ui_test_mode": True,
            "required_tenant_inputs": [
                "proofpoint_repository",
                "proofpoint_data_connection_id",
                "case_template_id",
                "charlotte_ai_activity_id",
            ],
        }

    def _request(
        self,
        method: str,
        path: str,
        query: dict[str, Any] | None = None,
        payload: dict[str, Any] | None = None,
        accept: str = "application/json",
        operation: str = "workflows_request",
    ) -> dict[str, Any]:
        params = prepare_api_parameters(self._clean_query(query or {}))
        suffix = f"?{urllib.parse.urlencode(params, doseq=True)}" if params else ""
        url = self.client.base_url.rstrip("/") + path + suffix
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(url, data=body, method=method)
        for key, value in self.client.get_headers().items():
            request.add_header(key, value)
        request.add_header("Accept", accept)
        if body is not None:
            request.add_header("Content-Type", "application/json")

        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read().decode("utf-8", errors="replace")
                content_type = response.headers.get("Content-Type", "")
                if "json" in content_type:
                    parsed = json.loads(raw) if raw else {}
                    return parsed if isinstance(parsed, dict) else {"resources": parsed}
                return {"content_type": content_type, "content": raw}
        except urllib.error.HTTPError as exc:
            details = exc.read().decode("utf-8", errors="replace")
            return _format_error_response(
                f"Falcon Workflows API request failed with HTTP {exc.code}",
                details={"status_code": exc.code, "body": details},
                operation=operation,
            )
        except Exception as exc:
            return _format_error_response(
                f"Falcon Workflows API request failed: {type(exc).__name__}: {exc}",
                operation=operation,
            )

    def _multipart_import(
        self,
        content: str,
        query: dict[str, Any],
        operation: str,
    ) -> dict[str, Any]:
        params = prepare_api_parameters(self._clean_query(query))
        suffix = f"?{urllib.parse.urlencode(params, doseq=True)}" if params else ""
        url = (
            self.client.base_url.rstrip("/") + "/workflows/entities/definitions/import/v1" + suffix
        )
        boundary = "----falcon-mcp-" + uuid.uuid4().hex
        body = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="data_file"; filename="workflow.json"\r\n'
            "Content-Type: application/json\r\n\r\n"
            f"{content}\r\n"
            f"--{boundary}--\r\n"
        ).encode("utf-8")
        request = urllib.request.Request(url, data=body, method="POST")
        for key, value in self.client.get_headers().items():
            request.add_header(key, value)
        request.add_header("Accept", "application/json")
        request.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")

        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                raw = response.read().decode("utf-8", errors="replace")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            details = exc.read().decode("utf-8", errors="replace")
            return _format_error_response(
                f"Falcon Workflows API request failed with HTTP {exc.code}",
                details={"status_code": exc.code, "body": details},
                operation=operation,
            )
        except Exception as exc:
            return _format_error_response(
                f"Falcon Workflows API request failed: {type(exc).__name__}: {exc}",
                operation=operation,
            )

    def _duplicate_workflow_by_name(self, name: str) -> dict[str, Any] | None:
        escaped = name.replace("'", "\\'")
        response = self.search_definitions(filter=f"name:'{escaped}'", limit=10)
        for item in response.get("resources", []):
            if isinstance(item, dict) and str(item.get("name") or "").casefold() == name.casefold():
                return item
        return None

    def _get_definition_state(self, definition_id: str) -> dict[str, Any] | None:
        response = self.search_definitions(filter=f"id:'{definition_id}'", limit=1)
        resources = response.get("resources", [])
        if resources and isinstance(resources[0], dict):
            return resources[0]
        return None

    def _set_definition_enabled(self, definition_id: str, enabled: bool) -> dict[str, Any]:
        before = self._get_definition_state(definition_id)
        response = self._request(
            "PATCH",
            "/workflows/entities/definitions/v1",
            payload={"ids": [definition_id], "enabled": enabled},
            operation="workflows_set_definition_enabled",
        )
        after = self._get_definition_state(definition_id)
        return {
            "definition_id": definition_id,
            "before": before,
            "after": after,
            "api_response": response,
        }

    @staticmethod
    def _workflow_content(workflow_definition: str | dict[str, Any]) -> str:
        if isinstance(workflow_definition, str):
            return workflow_definition
        return json.dumps(workflow_definition, indent=2, sort_keys=True)

    @staticmethod
    def _none_if_field(value: Any) -> Any:
        return None if isinstance(value, FieldInfo) else value

    @staticmethod
    def _field_value(value: Any) -> Any:
        if not isinstance(value, FieldInfo):
            return value
        default = value.default
        if default.__class__.__name__ == "PydanticUndefinedType":
            return None
        return default

    @classmethod
    def _clean_query(cls, query: dict[str, Any]) -> dict[str, Any]:
        return {
            key: value
            for key, value in query.items()
            if value is not None and not isinstance(value, FieldInfo)
        }

    @staticmethod
    def _proofpoint_template(
        workflow_name: str,
        proofpoint_repository: str,
        proofpoint_data_connection_id: str,
        case_template_id: str,
        training_sender_reference_set: str,
        assignee_reference_set: str,
        include_ai: bool,
        charlotte_ai_activity_id: str | None = None,
    ) -> dict[str, Any]:
        steps: list[dict[str, Any]] = [
            {
                "name": "filter_auto_resolved_or_training_sender",
                "type": "condition",
                "notes": (
                    "Skip auto-resolved Proofpoint incidents and sender domains in "
                    f"{training_sender_reference_set}."
                ),
            },
            {
                "name": "lookup_assignee",
                "type": "reference_set_lookup",
                "reference_set": assignee_reference_set,
            },
            {
                "name": "create_case",
                "type": "case_create",
                "case_template_id": case_template_id,
                "status": "new",
            },
            {
                "name": "recipient_correlation",
                "type": "ngsiem_query",
                "repository": proofpoint_repository,
                "query": "recipient_email = ${recipient} | head(10)",
            },
        ]
        if include_ai:
            steps.extend(
                [
                    {
                        "name": "charlotte_ai_triage",
                        "type": "charlotte_ai_llm",
                        "activity_id": charlotte_ai_activity_id,
                        "prompt_guardrails": [
                            "Return JSON only.",
                            "AI output is advisory only.",
                            "Analyst final review is required.",
                            "Do not auto-close, remediate, contain hosts, or disable users.",
                        ],
                    },
                    {
                        "name": "add_ai_triage_note",
                        "type": "case_comment",
                        "comment_prefix": "Charlotte AI Triage Summary",
                    },
                ]
            )
        return {
            "name": workflow_name,
            "enabled": False,
            "template_only": True,
            "source": {
                "product": "Proofpoint",
                "repository": proofpoint_repository,
                "data_connection_id": proofpoint_data_connection_id,
            },
            "safety": {
                "never_enable_automatically": True,
                "ui_test_mode_required": True,
                "import_disabled_by_default": True,
                "no_production_execution_by_default": True,
                "ai_output_advisory_only": include_ai,
                "analyst_review_required": include_ai,
                "no_auto_close": True,
                "no_remediation": True,
            },
            "required_dependencies": {
                "reference_sets": [
                    training_sender_reference_set,
                    assignee_reference_set,
                ],
                "case_fields": [
                    "entity_sourceEmail",
                    "entity_destinationEmail",
                    "entity_destinationUrl",
                    "pp_id",
                    "pp_source",
                    "pp_team",
                    "pp_attacker",
                    "pp_users",
                ],
            },
            "steps": steps,
        }
