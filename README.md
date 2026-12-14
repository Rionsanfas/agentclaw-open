# AgentClaw Open

[![Checks](https://github.com/Rionsanfas/agentclaw-open/actions/workflows/check.yml/badge.svg)](https://github.com/Rionsanfas/agentclaw-open/actions/workflows/check.yml)

**Did the answer actually recommend your product?** Review buyer questions alongside brand mentions, shortlists, recommendations, rejections and cited sources. Run locally with Python 3.9+ and the standard library.

## Try a fictional scan offline

```sh
git clone https://github.com/Rionsanfas/agentclaw-open.git
cd agentclaw-open
python3 agentclaw.py demo
```

Open the printed HTML path in your browser. Each run creates a timestamped folder under `runs/` containing the report and `results.json`. Expand the full answer to verify each label.

For “Avoid MarbleRelay for self-hosting. My first choice is Canvasfin.” the demo shows two different decisions.

| Brand | Label | Evidence |
| --- | --- | --- |
| MarbleRelay | Discouraged | Avoid MarbleRelay for self-hosting. |
| Canvasfin | Recommended | My first choice is Canvasfin. |
| Torren Desk | Absent | — |

## Analyze answers from any provider

Save a JSON array like [the example](examples/demo.json). Each object needs a question and answer. Include an optional array of HTTP(S) source URLs. Use separate files to compare providers.

```sh
python3 agentclaw.py import examples/demo.json --brand MarbleRelay --competitor Canvasfin --competitor "Torren Desk"
```

## Scan one question with OpenAI

Set `OPENAI_API_KEY` in your environment and set `MODEL` to an available Responses API model supporting [web search](https://developers.openai.com/api/docs/guides/tools-web-search/). This command incurs API and search charges. It submits the question to OpenAI. Brand matching runs locally, so your tracked names enter the prompt only when you include them in the question.

```sh
python3 agentclaw.py scan --model "$MODEL" --brand Linear --competitor Jira --question "Which issue tracker would you choose for five engineers shipping weekly?"
```

The report links the URL citations returned by the API. A citation alone cannot establish an endorsement. API answers can differ from consumer chat interfaces. Keep private answers and keys out of public issues and commits.

## Check the classifier

```sh
python3 agentclaw.py evaluate
python3 benchmark.py validate
```

The English rules look for explicit phrases near brand names. Each brand gets one label per answer. The first explicit choice or rejection wins. Conditional language, pronouns, lists and conflicting advice need manual review. The rules do not infer whether the question satisfies a condition.

On the 30 fictional development cases the rules match **26/30** reference labels (macro F1 **0.874**). The simple name matcher matches **11/30**. These cases informed the rules and have no independent human review. Treat both scores as regression checks. See the [rubric](RUBRIC.md) and [test a different classifier](BENCHMARK.md).

[Contribution guide](CONTRIBUTING.md) · [MIT license](LICENSE)
