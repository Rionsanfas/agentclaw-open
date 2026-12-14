<h1 align="center">AgentClaw Open</h1>

<p align="center">Track which brands AI recommends and see the words behind each decision.</p>

<p align="center">
  <a href="docs/demo.md">Sample report</a> ·
  <a href="ROADMAP.md">Roadmap</a> ·
  <a href="PRIVACY.md">Privacy</a> ·
  <a href="CONTRIBUTING.md">Contribute</a>
</p>

## Quick start

Run the demo offline with Python 3.9 or newer. No API key or extra packages required.

```sh
git clone https://github.com/Rionsanfas/agentclaw-open.git
cd agentclaw-open
python3 agentclaw.py demo
```

Open the printed HTML path in your browser. Each run creates a timestamped folder under `runs/` containing the report and `results.json`. Expand the full answer to verify each label.

## Read a result

In the [sample report](docs/demo.md), the answer cites MarbleRelay’s hosting page and advises the buyer to avoid MarbleRelay for self-hosting. Counting citations alone would miss that rejection.

Each tracked brand gets one [label](RUBRIC.md) per answer.

| Label | What the answer says |
| --- | --- |
| Absent | The brand doesn’t appear. |
| Mentioned | It names the brand in passing. |
| Shortlisted | It suggests comparing the brand with other options. |
| Recommended | It advises choosing the brand. |
| Discouraged | It advises against the brand. |

## Run your own analysis

<details>
<summary><strong>Import saved answers from any provider</strong> · offline</summary>

Save a JSON array like [the example](examples/demo.json). Each object needs a question and answer. Include an optional array of HTTP(S) source URLs. Use separate files to compare providers.

```sh
python3 agentclaw.py import examples/demo.json --brand MarbleRelay --competitor Canvasfin --competitor "Torren Desk"
```

</details>

<details>
<summary><strong>Ask one buyer question with OpenAI web search</strong> · paid API</summary>

Set `OPENAI_API_KEY` in your environment and set `MODEL` to an available Responses API model supporting [web search](https://developers.openai.com/api/docs/guides/tools-web-search/). This command incurs API and search charges. It submits the question to OpenAI. Brand matching runs locally, so your tracked names enter the prompt only when you include them in the question.

```sh
python3 agentclaw.py scan --model "$MODEL" --brand Linear --competitor Jira --question "Which issue tracker would you choose for five engineers shipping weekly?"
```

The report links the URL citations returned by the API. A citation alone cannot establish an endorsement. API answers can differ from consumer chat interfaces. Keep private answers and keys out of public issues and commits.

</details>

## Check the classifier

```sh
python3 agentclaw.py evaluate
python3 benchmark.py validate
```

The English rules look for explicit phrases near brand names. Each brand gets one label per answer. The first explicit choice or rejection wins. Conditional language, pronouns, lists and conflicting advice need manual review. The rules do not infer whether the question satisfies a condition.

On the 30 fictional development cases the rules match **26/30** reference labels (macro F1 **0.874**). The simple name matcher matches **11/30**. These cases informed the rules and have no independent human review. Treat both scores as regression checks. See the [rubric](RUBRIC.md) and [test a different classifier](BENCHMARK.md).

## Project direction

The next priority is comparing the same buyer question across runs. The [roadmap](ROADMAP.md) describes planned integrations and how each feature will be tested. The [privacy guide](PRIVACY.md) explains where answers go and how this project relates to the hosted AgentClaw product.

Found a sentence the rules misread? [Report a classification error](https://github.com/Rionsanfas/agentclaw-open/issues/new?template=classification.md) with a fictional example or [contribute a test](CONTRIBUTING.md).

[Build checks](https://github.com/Rionsanfas/agentclaw-open/actions/workflows/check.yml) · [MIT license](LICENSE) · [Code of conduct](CODE_OF_CONDUCT.md)
