# AgentClaw Open roadmap

The goal is to let a developer reproduce a buyer question, inspect the answer, and see whether advice about a brand changed. Priorities below are proposals. Dates depend on feedback and testing.

## Available on main

- Run a [fictional demo](docs/demo.md) or import saved answers locally.
- Ask one buyer question through the OpenAI Responses API with web search. Automated tests use a simulated response. Live provider verification is pending.
- Review five English labels, matching sentences and source links in HTML and JSON.
- Score a classifier against 30 fictional cases. The [benchmark](BENCHMARK.md) exports unlabeled examples and reports mistakes by label.

## Next milestones

| Priority | User outcome | How we’ll check it |
| --- | --- | --- |
| 1 · Repeat scans | Save a question set and compare two runs side by side. | Match by question, brand and provider. Flag missing answers, errors and model changes separately. Show the before and after quotes. |
| 2 · Better evidence | See where a rule is uncertain or misses a condition. | Add paired cases covering negation, conflicting advice and multiple brands. Review labels independently and publish disagreements and per-label scores. |
| 3 · More providers | Run the same questions with Gemini and Claude using your own keys. | Test each adapter against saved responses and a live smoke test. Preserve model identity and distinguish provider citations from links in ordinary text. |
| 4 · Automation | Read a saved report through MCP and send an optional webhook on completion. | Start with read-only access to a selected run. Test that external delivery is disabled by default and excludes keys and raw answers. |

## Later candidates

- Ollama for local generation and Perplexity for additional source comparisons.
- Arabic examples reviewed by fluent speakers, with separate scores for Arabic and English.
- Python SDK, a documented API and export workflows for Sheets, n8n and Slack.
- Search Console comparisons with separate measures for search clicks and AI recommendations.

## How to help

[Suggest a case](https://github.com/Rionsanfas/agentclaw-open/issues/new?template=classification.md) with two examples that differ by one buyer constraint. For instance, compare “We must self-host” with “We prefer self-hosting but can use the cloud.” Explain which decision should change and why.

See [contributing](CONTRIBUTING.md) for local checks and [project scope](PRIVACY.md#project-scope) for the boundary with the hosted service.
