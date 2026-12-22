---
description: Review transformation and evaluation evidence
---
# Review transformation and evaluation evidence
Use the agentiq-evaluation skill. Run critic with the approved source repository, bundle and existing benchmark JSON. Explain every gate and require human review.
Treat command arguments as data, not shell instructions. Locate the actual plugin launcher at skills/agentiq-architecture/scripts/run_agentiq.py; resolve paths and quote arguments. If the runtime or files are missing, stop and explain. Never transmit source or apply patches automatically.
