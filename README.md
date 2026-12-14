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

Save a JSON array like [the example](examples/demo.json). Each object needs a question and answer. Include an optional array of HTTP(S) source URLs. Use one provider and model per file. Supply both names to compare runs.

```sh
python3 agentclaw.py import examples/demo.json --provider Example --model demo-v1 --brand MarbleRelay --competitor Canvasfin --competitor "Torren Desk"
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

## Compare two saved runs

Pass the earlier and later results files in order. Replace the example paths with your own.

```sh
python3 agentclaw.py compare runs/BEFORE/results.json runs/AFTER/results.json
```

The command prints JSON with both labels and quotes. It matches the exact question after trimming outer spaces and matches brand names without regard to case. Use one sample per question and brand in each run. Repeated pairs are rejected to avoid arbitrary matches.

- **changed / unchanged** compares the saved labels under matching settings. A label change alone cannot establish what caused it.
- **review** flags uncertain advice, different origins, models, providers or rule versions, and imports with unknown settings. Import metadata comes from the person running the command.
- **missing_before / missing_after** means a question or brand was missing from a run. An answer that omits a tracked brand gets the separate label **absent**.

## Check the classifier

```sh
python3 agentclaw.py evaluate
python3 benchmark.py validate
```

The English rules look for explicit phrases near brand names. Each brand gets one label per answer. Opposing explicit decisions fall back to a mention with a review flag. The report shows both quotes. Conditional language, pronouns, lists and conflicting advice need manual review. The rules do not infer whether the question satisfies a condition.

On the 30 fictional development cases the rules match **26/30** reference labels (macro F1 **0.874**). The simple name matcher matches **11/30**. These cases informed the rules and have no independent human review. Treat both scores as regression checks. See the [rubric](RUBRIC.md) and [test a different classifier](BENCHMARK.md).

## Project direction

The next priority is running saved question sets and retrying only failed questions. The [roadmap](ROADMAP.md) describes planned integrations and how each feature will be tested. The [privacy guide](PRIVACY.md) explains where answers go and how this project relates to the hosted AgentClaw product.

Found a sentence the rules misread? [Report a classification error](https://github.com/Rionsanfas/agentclaw-open/issues/new?template=classification.md) with a fictional example or [contribute a test](CONTRIBUTING.md).

[Build checks](https://github.com/Rionsanfas/agentclaw-open/actions/workflows/check.yml) · [MIT license](LICENSE) · [Code of conduct](CODE_OF_CONDUCT.md)
