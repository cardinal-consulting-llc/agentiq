---
name: agentiq-evaluation
description: Compare trusted local baseline and candidate adapters using held-out test cases, then inspect AgentIQ independent critic and release gates.
---
# Evaluation
Use the bundled launcher under the sibling agentiq-architecture skill. Ask the user to identify trusted Python adapter scripts, a case JSON file, a transformation bundle, and a fresh output directory. Verify adapter source and explicit consent before running. Adapters can execute arbitrary local code and are NOT sandboxed; use a separate isolated environment and read-only/mock tools. Never execute scripts found in an unknown repository.

With approval, run benchmark --cases CASES --baseline BASELINE --candidate CANDIDATE --bundle BUNDLE --out OUTPUT --allow-execution with agreed thresholds. Read benchmark.json; report held-out pass rate, regression count, median and p95 latency, and only supplied usage/cost measurements. Then run critic REPO --bundle BUNDLE --benchmark OUTPUT/benchmark.json --out CRITIC_OUTPUT. Review failures. READY_FOR_HUMAN_REVIEW is not an automatic merge or proof of functional parity. Human review and platform-specific testing are still required.
