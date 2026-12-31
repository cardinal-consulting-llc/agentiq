# AgentIQ v0.4.0
Cardinal Consulting LLC — private development preview.

Local-first architecture modernization for agent repositories. No cloud accounts, dependencies, paid APIs or external services are required for the included examples. Python 3.10+.

## Release scope

- v0.1: read-only repository scan, exact duplicate detection, risk findings, SKILL.md drafts.
- v0.2: concept-normalized TF-IDF cosine similarity, source-located candidates, graph of explicitly declared agent/skill/tool/MCP references and top-level Python functions; JSON + HTML.
- v0.3: draft source patches and candidate files for exact and human-approved semantic skill extraction, narrow function conversion, executable allowlisted deterministic workflows.
- v0.4: independent contract judge, held-out case runner, baseline vs candidate latency/reported usage metrics, regression gates, and static integrity/permission critic.

## Run the included example

Unzip, enter the AgentIQ directory, and run:

    python -m unittest discover -s tests -v
    python -m agentiq --version
    python -m agentiq analyze examples/advanced --out my-analysis

Open my-analysis/report.html. The existing advanced-analysis/ report is included for immediate inspection. Graph and candidate IDs are in architecture.json and graph.json.

Example candidates (from the included fixture):

    python -m agentiq refactor examples/advanced --id 4ddc66ef10451789 --name source-validation --description "Verify claims against sources." --out my-skill
    python -m agentiq refactor examples/advanced --id 766de3c1f4507f92 --name corroborate-evidence --description "Corroborate claims using source evidence." --canonical a --out my-semantic
    python -m agentiq refactor examples/advanced --id a6634bbe4ebc008a --out my-function

For semantic candidates, inspect both source sections before choosing canonical a or b; the optimizer does not silently merge unique requirements. Each result contains candidate/ files, candidate.patch (changed existing files only), and manifest.json. Generated files are not included in the patch; copy/register them during human-led integration. Never apply a draft directly to production. Source repositories are not modified.

## Deterministic workflow

    python -m agentiq workflow examples/eval/workflow.json --out my-workflow
    echo '[3,4,5]' | python my-workflow/run.py

Output is 12. The compiler accepts an explicit JSON sequence of allowlisted operations only; inputs come from the initial input or preceding steps. Supported operations: sum_numbers, validate_json (syntax only), normalize_date (strict YYYY-MM-DD). It rejects unknown operations/forward dependencies; input compatibility is checked at runtime. It does not infer arbitrary workflows or replace an entire agent automatically.

## Independent benchmark and critic

The bundled candidate adapter runs the actual generated sum_numbers function in demo-function/candidate/functions/deterministic.py. Baseline is an intentionally simple synthetic implementation. It is not an LLM benchmark. The supplied test cases have calibration/heldout labels; all runs are recorded, only heldout runs determine the gate.

    python -m agentiq benchmark --cases examples/eval/cases.json --baseline examples/eval/baseline.py --candidate examples/eval/candidate.py --bundle demo-function --out my-benchmark --allow-execution --repeats 2
    python -m agentiq critic examples/advanced --bundle demo-function --benchmark my-benchmark/benchmark.json --out my-critic

The CLI returns 1 on a failed gate. Open my-benchmark/benchmark.html. The built-in benchmark reports exact output checks, required/forbidden tool and skill telemetry checks, pass rate, median and p95 latency, optional reported token/cost totals, and individual regressions. Optional policies: --min-success, --max-regression, --max-latency-ratio, --max-cost-ratio. Missing usage prevents a configured cost ratio gate from passing. No fabricated token or cost metrics.

### Adapter protocol (trusted Python only)

Input: JSON on stdin. Output: a JSON object on stdout; either {"output": value} or {"error":"error-code"}. Optional "tools" and "skills" arrays report executed tools and activated skills; optional "usage" object reports nonnegative input_tokens, output_tokens, cost_usd. These are self-reported, not independently metered. Any logging should go to stderr. Cases contain unique id, input, expected or expected_error, optional split (heldout or calibration), required_tools, forbidden_tools, required_skills. Adapters can be written to invoke real agent applications and capture traces; this release does not ship a live Claude/Kiro/Bedrock runtime integration.

Execution is explicitly opt-in. Adapters are trusted local code, not sandboxed. A temporary cwd, stripped environment, no shell and a timeout are not security isolation; do not run unknown adapters, sensitive production tools or untrusted uploads. The benchmark manifest hash records which bundle was declared but does not prove the adapter ran it. A human must review all evidence. For real runs, use a separate isolated environment and mock or read-only tools.

The critic checks original and candidate SHA-256 hashes, manifest inventory, new static risk findings, new supported JSON permission declarations, passing benchmark and matching bundle manifest hash. READY_FOR_HUMAN_REVIEW is not automatic approval or deployment. The critic cannot validate effective authorization or prevent fabricated adapter results.

## Scan a private repository

    python -m agentiq analyze /path/to/repository --out /path/to/new-output

Use dedicated new or empty output directories outside the input repo (or under its .agentiq folder). Review generated files before sharing: source instructions, paths, names and hashes can be sensitive. No code from a scanned repository is executed by scan/analyze/refactor.

## Known limitations

Concept normalization is a transparent local heuristic, not model-based semantic understanding. Similar sections can differ in negation, policy, scope or intent. JSON field and Markdown reference parsing is partial; no complete program call graph, effective permission computation, or production equivalence proof. Function transforms cover only exact narrow instructions; arbitrary business logic and agent-to-workflow inference are not implemented. Draft patches must be connected to the platform's actual activation or tool registration mechanism. Evaluation uses exact JSON and trace assertions, not an independent LLM judge. No hosted service, paid licensing system or marketplace publication. This is an MVP, not a security certification or commercial-ready agent optimizer.

## Included evidence

- demo-skill/, demo-semantic/, demo-function/: draft candidate source and patches
- demo-workflow/: executable sample workflow
- tests/: unit tests; run locally to verify this release.

Source: agentiq/core.py, architecture.py, transforms.py, deterministic.py, evaluation.py, cli.py.

## Kiro Power
The root plugin.json and bundled skills integrate the local engine with Kiro. See [Kiro setup](KIRO_SETUP.md). The Power imports from a local folder. Public registry listing requires a public repository, support contact and Kiro registry review. No Kiro IDE activation has yet been verified.

## License and support

Copyright 2026 Cardinal Consulting LLC. Licensed under the [Apache License 2.0](LICENSE). See the [privacy notice](PRIVACY.md). Support: email cardinalcapitaladmin@gmail.com or open an [issue](https://github.com/cardinal-consulting-llc/agentiq/issues). Do not post confidential source code or credentials.

## Cross-platform distribution

- [Kiro Power](KIRO_SETUP.md): import the repository URL.
- [Claude Code plugin](CLAUDE_SETUP.md): use the Cardinal Consulting marketplace or a local plugin directory.
- [ChatGPT plugin](CHATGPT_SETUP.md): build the self-contained skills package.

All use the same v0.4.0 engine. Platform activation and public directory reviews remain unverified.

## Publisher

Publisher and maintainer: **Cardinal Consulting LLC**. Contact: cardinalcapitaladmin@gmail.com. Packaging release 0.4.1 is a publisher-metadata-only update; the analysis engine remains v0.4.0.

## Other Cardinal plugins in this repository

- [Cardinal Portfolio Lens](plugins/cardinal-portfolio-lens): general stock and portfolio research for individual investors, with no personal recommendations.
- [Cardinal Adviser Desk](plugins/cardinal-adviser-desk): draft investment research for qualified professionals to review.
- [Cardinal Stock Scorecard](plugins/cardinal-stock-scorecard): compares AI stock skills by locking their calls first and grading them later by the same rules.
