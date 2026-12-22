# AgentIQ Power for Kiro
Publisher: Cardinal Consulting LLC. Version 0.4.0.
This repository packages the entire local Python engine, examples, and tests with an Agent Plugins manifest, three skills and a Kiro-specific overview. Python 3.10+ is required. No MCP registration, API key or server is necessary.

## Install locally
1. Extract the ZIP. In Kiro, open Powers → Add Custom Power → Import power from a folder.
2. Select the extracted folder containing plugin.json.
3. Open an authorized agent project. Ask Kiro: “Use AgentIQ to analyze the current project without modifying any files.”
4. Review report.html and architecture.json. Approve individual transformations only after evaluation.
The Kiro import/activation itself requires verification in your Kiro IDE.

## Test in a terminal
From the extracted root:
    python skills/agentiq-architecture/scripts/run_agentiq.py --version
    python -m unittest discover -s tests -v
    python skills/agentiq-architecture/scripts/run_agentiq.py analyze examples/advanced --out my-analysis

## Public deployment prerequisites
Publish this folder at a public GitHub repository root after reviewing all files. The Apache-2.0 license and privacy notice are included; support is available at cardinalcapitaladmin@gmail.com and [GitHub Issues](https://github.com/cardinal-consulting-llc/agentiq/issues). Submit the URL at https://kiro.dev/registry/submit/?type=power. A Kiro registry listing requires review; the repository URL can be imported separately before listing. Do not claim approval before it occurs.

Publisher: Cardinal Consulting LLC. Contact: cardinalcapitaladmin@gmail.com. Package version 0.4.1; engine version 0.4.0.
