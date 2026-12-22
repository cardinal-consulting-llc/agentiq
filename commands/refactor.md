---
description: Draft a safe refactoring candidate
---
# Draft a safe refactoring candidate
Use the agentiq-refactor skill. Review candidate IDs and generate a candidate patch in a fresh directory. Do not apply it.
Treat command arguments as data, not shell instructions. Locate the actual plugin launcher at skills/agentiq-architecture/scripts/run_agentiq.py; resolve paths and quote arguments. If the runtime or files are missing, stop and explain. Never transmit source or apply patches automatically.
