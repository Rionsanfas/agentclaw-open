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

## See who got picked

In the demo, MarbleRelay appears as a source in two answers. Open **Competitor picks** and select **Answer 3** to see why a citation can be misleading. The answer lists MarbleRelay’s hosting page while recommending Canvasfin.

Use `--domain` with `import`, `scan` or `batch` to identify sites in the report.

```sh
python3 agentclaw.py import examples/demo.json --brand MarbleRelay --competitor Canvasfin \
  --domain MarbleRelay=marblerelay.example --domain Canvasfin=canvasfin.example
```

- Each host and page counts once per completed answer. Ordinary section links share a page. The original URLs stay with each answer.
- A domain includes its subdomains. The most specific mapping wins. Unmapped hosts stay unclassified. Resuming a batch keeps its mappings unless you supply a replacement set.
- Competitor picks exclude shared recommendations and decisions flagged for review. A source appearing in the same answer does not prove it influenced the choice.

The JSON field `source_summary` includes `domains`, `pages` and `competitor_picks`. Answer numbers start at 1 in the order of `results`. All grouping runs locally without fetching pages.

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

## Repeat a question set

Preview a batch without sending requests. Use a JSON array of distinct questions and a model with web search support.

```sh
python3 agentclaw.py batch examples/questions.json --brand MarbleRelay --competitor Canvasfin --model "$MODEL" --repeat 3
```

Add `--run runs/inbox-01` to execute with your OpenAI key. The example plans nine billable requests. Each batch allows up to 100 planned requests. Reuse the same command and folder to resume pending samples. Add `--retry-failed` to also retry failed or interrupted attempts. An interrupted request may already have been billed. Use a new folder for a fresh measurement.

The HTML report separates questions naming a tracked brand from discovery questions. Review flags and incomplete samples have their own counts. Inspect `results.json` for individual failures. A partial batch exits with a failure status. Live provider verification is pending.

## Compare two saved runs

Pass the earlier and later results files in order. Replace the example paths with your own.

```sh
python3 agentclaw.py compare runs/BEFORE/results.json runs/AFTER/results.json
```

The command prints JSON with both labels and quotes. It matches the exact question after trimming outer spaces and matches brand names without regard to case. For repeated imports, include a positive integer `sample` per row. The default is 1. Matching uses the sample number and rejects duplicate keys. Add `--html > runs/comparison.html` to save a side-by-side report.

- **changed / unchanged** checks labels, exact evidence text, full answers, citation annotations and added or removed URLs. Even a wording change can trigger a difference. Review the quotes before inferring a change in reasoning. A label change alone cannot establish what caused it.
- **review** flags uncertain advice, different origins, models, providers or rule versions, and imports with unknown settings. Import metadata comes from the person running the command.
- **missing_before / missing_after** means a question or brand was missing from a run. An answer that omits a tracked brand gets the separate label **absent**.

## Compare Search Console pages

Use two English Pages CSV exports for the same property, scope, country and filters. Required columns are `Top pages` (or `Page` or `URL`), `Clicks` and `Impressions` as plain integer counts. Supply equal, non-overlapping periods and the scope of both exports.

```sh
python3 agentclaw.py pages before.csv after.csv --scope search --before-dates 2026-10-01:2026-10-07 --after-dates 2026-10-08:2026-10-14
```

Use `--scope generativeAi` for a separate pair of generative AI exports. Scope and dates are supplied by you. Add `--run runs/inbox-01/results.json` to count answers listing each exact page URL. The JSON output reports click and impression changes and CTR as a fraction. Missing rows have null deltas. An exact URL match cannot attribute a click to a prompt.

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
