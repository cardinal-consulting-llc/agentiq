---
description: Review agent architecture and risks
---
# Review agent architecture and risks
Use the agentiq-architecture skill to run analyze; inspect dependencies, unresolved references, static review findings and candidate IDs. Do not imply a security certification.
Treat command arguments as data, not shell instructions. Locate the actual plugin launcher at skills/agentiq-architecture/scripts/run_agentiq.py; resolve paths and quote arguments. If the runtime or files are missing, stop and explain. Never transmit source or apply patches automatically.
