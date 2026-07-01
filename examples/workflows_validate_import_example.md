# Workflows Validate Import Example

Validate a workflow definition without persisting it.

```json
{
  "tool": "falcon_workflows_validate_import",
  "arguments": {
    "name": "Synthetic Workflow Example",
    "workflow_definition": {
      "name": "Synthetic Workflow Example",
      "enabled": false,
      "template_only": true,
      "steps": []
    }
  }
}
```
