# AgentIQ for Claude Code

Publisher: Cardinal Consulting LLC. Apache-2.0. Python 3.10+.

From a Claude Code session:
```
/plugin marketplace add cardinal-consulting-llc/agentiq
/plugin install agentiq@cardinal-consulting
```

Alternatively, clone the repository, then start a test session with `claude --plugin-dir /path/to/agentiq`.
Run `claude plugin validate /path/to/agentiq` before sharing.
Available commands: /agentiq:scan, /agentiq:audit, /agentiq:extract, /agentiq:refactor, /agentiq:benchmark, /agentiq:critic.
Commands use the same three skills and Python engine as Kiro. They do not implement automatic migration, automatic patch application, or a hosted service.
Use only authorized repositories. Benchmark adapters can execute arbitrary code; run trusted adapters only in a separate isolated environment with explicit approval.
The launcher and package layout were locally checked; Claude Code runtime activation has not yet been verified.

Publisher: Cardinal Consulting LLC. Contact: cardinalcapitaladmin@gmail.com. Package version 0.4.1; engine version 0.4.0.
