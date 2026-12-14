# Privacy and project scope

## What leaves your machine?

| Action | Data flow |
| --- | --- |
| Demo, import, compare, pages, batch preview, evaluate and benchmark commands | Processing runs locally. These commands make no network requests. |
| Live scan or batch | The CLI sends your question, selected model and search settings to OpenAI with your API key for authentication. It requests web search and sets `store: false`. Tracked brand names are matched locally unless you include them in the question. |
| Open the HTML report | The report uses embedded styles and loads no external scripts. Following a source link visits that site. |

Review [OpenAI’s API data controls](https://developers.openai.com/api/docs/guides/your-data/) before submitting sensitive questions. The request setting alone provides no guarantee of zero retention.

## Local files

Each successful demo, import or scan writes `runs/<timestamp>/report.html` and `results.json` under your working directory. These plain-text files include questions, full answers, tracked brands, evidence and source URLs. Anyone with access to the folder can read them. Remove a run’s folder when you no longer need it. Original imports and backups are separate copies. Comparison output includes buyer questions, brand names and evidence. Treat redirected output as private scan data.

Batch folders also store questions, settings and completed answers in `batch.json` to support recovery. Delete the entire folder to remove its checkpoints. The pages command reads local CSV exports and prints page URLs and metrics to standard output. Store exports and redirected reports outside version control.

The repository ignores `runs/` and environment files by default. A custom import file elsewhere in the repository can still be committed. Keep private inputs outside your checkout, use the environment for credentials, and check staged changes before sharing. Use fictional examples in public issues.

## Project scope

**AgentClaw Open** contains the local scanner, report generator, evaluation code and fictional benchmark. It runs independently of the hosted service. The [MIT license](LICENSE) covers the contents of this repository.

**Hosted AgentClaw** is developed separately. Customer workspaces, production infrastructure, proprietary opportunity prioritization and managed workflows are outside this project. The CLI has no AgentClaw account requirement and sends no reports to AgentClaw.

See the [roadmap](ROADMAP.md) for proposed optional integrations.
