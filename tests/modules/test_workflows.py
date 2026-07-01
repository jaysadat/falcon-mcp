"""
Tests for the Falcon Workflows module.
"""

import io
import json
import unittest
import urllib.error
from unittest.mock import patch

from falcon_mcp.modules.workflows import WorkflowsModule
from tests.modules.utils.test_modules import TestModules


class MockHTTPResponse:
    def __init__(self, body: dict | str, content_type: str = "application/json"):
        self.body = body
        self.headers = {"Content-Type": content_type}

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self):
        if isinstance(self.body, str):
            return self.body.encode("utf-8")
        return json.dumps(self.body).encode("utf-8")


class TestWorkflowsModule(TestModules):
    """Test cases for the Workflows module."""

    def setUp(self):
        self.setup_module(WorkflowsModule)
        self.mock_client.base_url = "https://api.example.test"
        self.mock_client.get_headers.return_value = {"X-Test-Auth": "test-token"}

    def test_register_tools(self):
        expected_tools = [
            "falcon_workflows_list_activities",
            "falcon_workflows_list_triggers",
            "falcon_workflows_search_definitions",
            "falcon_workflows_export_definition",
            "falcon_workflows_list_executions",
            "falcon_workflows_get_execution",
            "falcon_workflows_validate_import",
            "falcon_workflows_import_definition",
            "falcon_workflows_enable_definition",
            "falcon_workflows_disable_definition",
            "falcon_workflows_mock_execute",
            "falcon_workflows_execute",
            "falcon_workflows_generate_proofpoint_case_creation",
            "falcon_workflows_generate_proofpoint_case_creation_ai",
        ]
        self.assert_tools_registered(expected_tools)

    def test_register_resources(self):
        expected_resources = [
            "falcon_workflows_filter_fql_guide",
        ]
        self.assert_resources_registered(expected_resources)

    @patch("falcon_mcp.modules.workflows.urllib.request.urlopen")
    def test_read_only_tools_call_expected_endpoints(self, mock_urlopen):
        mock_urlopen.return_value = MockHTTPResponse({"resources": [{"id": "activity-1"}]})

        result = self.module.list_activities(
            limit=10, offset=2, filter="enabled:true", sort="name.asc"
        )

        request = mock_urlopen.call_args[0][0]
        self.assertEqual(request.get_method(), "GET")
        self.assertIn("/workflows/combined/activities/v1", request.full_url)
        self.assertIn("limit=10", request.full_url)
        self.assertIn("offset=2", request.full_url)
        self.assertEqual(result["resources"][0]["id"], "activity-1")

    @patch("falcon_mcp.modules.workflows.urllib.request.urlopen")
    def test_export_definition_requests_yaml(self, mock_urlopen):
        mock_urlopen.return_value = MockHTTPResponse("name: Example", "application/yaml")

        result = self.module.export_definition(definition_id="definition-1")

        request = mock_urlopen.call_args[0][0]
        self.assertEqual(request.get_method(), "GET")
        self.assertIn("/workflows/entities/definitions/export/v1", request.full_url)
        self.assertIn("id=definition-1", request.full_url)
        self.assertEqual(result["content"], "name: Example")

    @patch("falcon_mcp.modules.workflows.urllib.request.urlopen")
    def test_get_execution_calls_expected_endpoint(self, mock_urlopen):
        mock_urlopen.return_value = MockHTTPResponse({"resources": [{"id": "execution-1"}]})

        result = self.module.get_execution(execution_id="execution-1")

        request = mock_urlopen.call_args[0][0]
        self.assertEqual(request.get_method(), "GET")
        self.assertIn("/workflows/entities/executions/v1", request.full_url)
        self.assertIn("ids=execution-1", request.full_url)
        self.assertEqual(result["resources"][0]["id"], "execution-1")

    @patch.object(WorkflowsModule, "_multipart_import")
    def test_validate_import_success(self, mock_multipart):
        mock_multipart.return_value = {"resources": [{"valid": True}], "errors": []}

        result = self.module.validate_import(
            workflow_definition={"name": "Example"}, name="Example"
        )

        mock_multipart.assert_called_once()
        self.assertTrue(result["validated_only"])
        self.assertTrue(result["valid"])

    def test_import_defaults_disabled(self):
        with (
            patch.object(self.module, "_duplicate_workflow_by_name", return_value=None),
            patch.object(self.module, "_multipart_import") as mock_multipart,
        ):
            mock_multipart.side_effect = [
                {"resources": [{"valid": True}], "errors": []},
                {"resources": [{"id": "definition-1", "enabled": False}]},
            ]

            result = self.module.import_definition(
                workflow_definition={"name": "Example"},
                name="Example",
            )

        import_query = mock_multipart.call_args_list[1].kwargs["query"]
        self.assertEqual(import_query["enabled"], "false")
        self.assertTrue(result["imported_disabled_by_default"])

    def test_import_refuses_duplicate_unless_allowed(self):
        with patch.object(
            self.module,
            "_duplicate_workflow_by_name",
            return_value={"id": "existing", "name": "Example"},
        ):
            result = self.module.import_definition(
                workflow_definition={"name": "Example"},
                name="Example",
            )

        self.assertTrue(result["refused"])
        self.assertIn("allow_update_existing", result["reason"])

    def test_import_allows_duplicate_when_explicit(self):
        with (
            patch.object(
                self.module,
                "_duplicate_workflow_by_name",
                return_value={"id": "existing", "name": "Example"},
            ),
            patch.object(self.module, "_multipart_import") as mock_multipart,
        ):
            mock_multipart.side_effect = [
                {"resources": [{"valid": True}], "errors": []},
                {"resources": [{"id": "existing", "enabled": False}]},
            ]

            result = self.module.import_definition(
                workflow_definition={"name": "Example"},
                name="Example",
                allow_update_existing=True,
            )

        self.assertFalse(result.get("refused", False))
        import_query = mock_multipart.call_args_list[1].kwargs["query"]
        self.assertEqual(import_query["update"], "true")

    @patch.object(WorkflowsModule, "_set_definition_enabled")
    def test_enable_refuses_without_approval(self, mock_set_enabled):
        result = self.module.enable_definition(
            definition_id="definition-1",
            allow_production_enable=False,
        )

        self.assertTrue(result["refused"])
        mock_set_enabled.assert_not_called()

    @patch.object(WorkflowsModule, "_set_definition_enabled")
    def test_enable_allowed_with_approval(self, mock_set_enabled):
        mock_set_enabled.return_value = {"after": {"enabled": True}}

        result = self.module.enable_definition(
            definition_id="definition-1",
            allow_production_enable=True,
        )

        mock_set_enabled.assert_called_once_with("definition-1", True)
        self.assertTrue(result["after"]["enabled"])

    @patch.object(WorkflowsModule, "_request")
    def test_execute_refuses_without_approval(self, mock_request):
        result = self.module.execute(definition_id="definition-1", allow_execute=False)

        self.assertTrue(result["refused"])
        self.assertFalse(result["actual_execution"])
        mock_request.assert_not_called()

    @patch.object(WorkflowsModule, "mock_execute")
    def test_execute_dry_run_uses_mock_execute(self, mock_execute):
        mock_execute.return_value = {"mock_execution": True, "actual_execution": False}

        result = self.module.execute(
            definition_id="definition-1",
            allow_execute=True,
            dry_run=True,
            inputs={"key": "value"},
        )

        mock_execute.assert_called_once_with(definition_id="definition-1", inputs={"key": "value"})
        self.assertTrue(result["mock_execution"])
        self.assertTrue(result["dry_run"])

    @patch.object(WorkflowsModule, "_request")
    def test_execute_actual_requires_explicit_non_dry_run(self, mock_request):
        mock_request.return_value = {"resources": [{"id": "execution-1"}]}

        result = self.module.execute(
            definition_id="definition-1",
            allow_execute=True,
            dry_run=False,
            inputs={"key": "value"},
        )

        mock_request.assert_called_once()
        self.assertTrue(result["actual_execution"])
        self.assertFalse(result["dry_run"])

    @patch.object(WorkflowsModule, "_request")
    def test_mock_execute_allowed(self, mock_request):
        mock_request.return_value = {"resources": [{"status": "success"}]}

        result = self.module.mock_execute(
            definition_id="definition-1",
            sample_payload={"incident_id": "synthetic-incident-1"},
        )

        mock_request.assert_called_once()
        self.assertTrue(result["mock_execution"])
        self.assertFalse(result["actual_execution"])

    @patch("falcon_mcp.modules.workflows.urllib.request.urlopen")
    def test_error_handling_for_common_http_errors(self, mock_urlopen):
        for status in (401, 403, 404, 429):
            with self.subTest(status=status):
                mock_urlopen.side_effect = urllib.error.HTTPError(
                    url="https://api.example.test/workflows",
                    code=status,
                    msg="error",
                    hdrs={},
                    fp=io.BytesIO(b'{"errors":[{"message":"failure"}]}'),
                )

                result = self.module.list_triggers(limit=1)

                self.assertIn("error", result)
                self.assertIn(f"HTTP {status}", result["error"])

    def test_proofpoint_generator_requires_tenant_inputs_and_stays_disabled(self):
        result = self.module.generate_proofpoint_case_creation(
            proofpoint_repository="proofpoint-synthetic",
            proofpoint_data_connection_id="data-connection-placeholder",
            case_template_id="case-template-placeholder",
        )
        content = result["content"]

        self.assertTrue(result["never_enabled_automatically"])
        self.assertFalse(result["definition"]["enabled"])
        self.assertTrue(result["definition"]["template_only"])
        self.assertIn("proofpoint_repository", result["required_tenant_inputs"])
        self.assertIn("proofpoint-synthetic", content)
        self.assertNotIn("allow_execute", content)
        self.assertNotIn("actual_execution", content)

    def test_proofpoint_generator_has_no_tenant_defaults(self):
        result = self.module.generate_proofpoint_case_creation(
            proofpoint_repository="proofpoint-synthetic",
            proofpoint_data_connection_id="data-connection-placeholder",
            case_template_id="case-template-placeholder",
        )
        content = result["content"]

        forbidden_values = [
            "tenant-workflow-id-placeholder",
            "tenant-ai-workflow-id-placeholder",
            "tenant-repo-cid-placeholder",
            "tenant-data-connection-id-placeholder",
        ]
        for value in forbidden_values:
            self.assertNotIn(value, content)

    def test_proofpoint_ai_generator_safety_guardrails(self):
        result = self.module.generate_proofpoint_case_creation_ai(
            proofpoint_repository="proofpoint-synthetic",
            proofpoint_data_connection_id="data-connection-placeholder",
            case_template_id="case-template-placeholder",
            charlotte_ai_activity_id="charlotte-ai-placeholder",
        )
        content = result["content"]
        safety = result["definition"]["safety"]

        self.assertFalse(result["definition"]["enabled"])
        self.assertTrue(safety["ai_output_advisory_only"])
        self.assertTrue(safety["analyst_review_required"])
        self.assertTrue(safety["no_auto_close"])
        self.assertTrue(safety["no_remediation"])
        self.assertIn("AI output is advisory only", content)
        self.assertIn("Analyst final review is required", content)
        self.assertNotIn('"status": "closed"', content)
        self.assertNotIn('"type": "remediation"', content)


if __name__ == "__main__":
    unittest.main()
