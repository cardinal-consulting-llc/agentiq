---
name: agentiq-refactor
description: Generate reviewable skill extraction, deterministic function, and explicit workflow transformation candidates from AgentIQ findings.
---
# Refactoring
Use the bundled launcher under the sibling agentiq-architecture skill. First analyze the authorized repository and identify a candidate ID in architecture.json. For a skill extraction, obtain a valid lowercase hyphenated name and useful activation description. For semantic extraction, show both sections and ask the user to select canonical a or b; preserve unique requirements and security constraints. Generate a candidate with refactor REPO --id ID --out OUTPUT and the required --name, --description and --canonical options. For function conversion use the same command without skill options. For explicit deterministic workflow JSON, use workflow SPEC --out OUTPUT.

Read manifest.json and candidate.patch. Explain which files are changed or generated, what needs platform-specific tool/skill registration, and why the candidate is not yet validated. Never automatically apply patches, remove permission checks, merge, or deploy. Use the evaluation skill for a release gate. If the operation is unsupported, report the limitation rather than improvising a destructive rewrite.
