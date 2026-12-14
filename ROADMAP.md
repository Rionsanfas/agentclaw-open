# AgentClaw Open roadmap

The goal is to let a developer reproduce a buyer question, inspect the answer, and see whether advice about a brand changed. Priorities below are proposals. Dates depend on feedback and testing.

## Available on main

- Run a [fictional demo](docs/demo.md) or import saved answers locally.
- Ask one buyer question through the OpenAI Responses API with web search. Automated tests use a simulated response. Live provider verification is pending.
- Review five English labels, matching sentences and source links in HTML and JSON.
- Compare two saved runs locally with [the comparison command](README.md#compare-two-saved-runs). Inspect both quotes, missing pairs and changes in scan settings.
- Flag conflicting recommendations and conditional advice for human review.
- Score a classifier against 30 fictional cases. The [benchmark](BENCHMARK.md) exports unlabeled examples and reports mistakes by label.
- Preview and resume repeated question sets with per-sample checkpoints. The report separates named questions, discovery questions and uncertain labels.
- Compare quotes, answers, URL changes and provider citation metadata in JSON or HTML.
- Compare two Search Console Pages CSV exports locally and count exact matches in saved answer sources.
- [Inspect competitor picks](README.md#see-who-got-picked) alongside owned sources. Count distinct answers per page and host, then jump to the evidence.

## Next milestones

### 1. Repeatable buyer questions

A buyer asks “Which shared inbox can my team self-host?” We should be able to tell whether the same product wins repeatedly, which alternatives appear and how often the answer is unclear.

- Save a question set with stable IDs, buyer constraints, market, language, brand aliases and domains. Capture the market and language as explicit settings.
- Verify one live OpenAI scan and a small resumed batch. Measure cost per completed sample and expose budget limits.
- Summarize variation across repeats by question and provider. Keep the question mix fixed when comparing two periods.

**Acceptance example.** Five attempts yield two recommendations, one shortlist, one rejection and one timeout. Show two recommendations in four usable answers and one failed attempt. Report ambiguous answers separately. A missing response cannot count as an absent brand.

### 2. Citation and decision evidence

For each question, show the exact URLs cited when a competitor wins, when the target wins and when the target is discouraged. Add an explicit third-party category to the current owned, competitor and unclassified groups.

- Connect saved provider citation spans to the exact answer passages in the report. Verify whether a source supports the specific claim before drawing conclusions.
- Flag previously unseen alternatives for confirmation before adding them to a tracked set.
- Expand paired tests for quoted claims, pronouns, buyer constraints and indirect advice. Review labels independently and publish disagreements and per-label scores.

**Acceptance example.** The [self-hosting demo](docs/demo.md) cites MarbleRelay while recommending Canvasfin. Keep the citation, the rejection and the competitor recommendation visible together. A source appearing alongside a decision does not establish causation.

### 3. SEO checks for the pages in the report

Build on the local Pages CSV comparison for an owned property. Compare clicks, impressions and CTR across matching date ranges. Show regular Search and generative AI metrics separately. Preserve source scope, date range, page and country. Keep missing data distinct from zero.

- Offer read-only Search Console access after validating the import. Google’s [generative AI scope](https://developers.google.com/search/blog/2026/12/search-console-api-ai-platforms) omits query-level breakdowns and average position. Join by page and period. Never attribute a click to a particular test prompt.
- For selected owned pages, check response status, redirect destination, canonical URL, indexing directives and readable headings. Label the fetch method. A local fetch alone cannot verify what an AI provider retrieved.
- Let users record a page change and rerun the original question set. Show the observed changes with the supporting answers and search metrics.

**Acceptance example.** A cited URL redirects to a new page. Display the cited URL and destination together, flag the redirect and preserve both pages’ original metrics.

### 4. Provider coverage and automation

- Add Gemini and Claude with fixture tests and one live smoke test per adapter. Record whether each observation came from an API, a saved answer or a consumer interface.
- Start MCP with read-only access to one selected run. Add opt-in completion webhooks that omit credentials and raw answers by default.

## Later candidates

- Ollama for local generation and Perplexity for additional source comparisons.
- Arabic examples reviewed by fluent speakers, with separate scores for Arabic and English.
- Python SDK, a documented API and export workflows for Sheets, n8n and Slack.

## Related projects

| Project | Design reference |
| --- | --- |
| [GEO_public](https://github.com/sjarmak/GEO_public) | Repeated observations and regression checks |
| [Limelit Open](https://github.com/limelit-co/open) | Branded question filters, source ownership and missing answers |
| [CiteGEO](https://github.com/ankit373/citegeo) | Citation gaps and observed competitors |
| [OneGlanse](https://github.com/oneglanse/oneglanse) | Consumer interface measurements |
| [AWS citation analysis sample](https://github.com/aws-samples/sample-llm-search-citation-analysis-with-amazon-bedrock) | Competitor and source reporting |
| [CrawlSEO](https://github.com/crawlseo/crawlseo) | Page inspection and read-only MCP |
| [Open SEO Crawler](https://github.com/puneetindersingh/open-seo-crawler) | Canonical URLs, redirects and crawler comparisons |
| [Deep in GSC](https://github.com/melihandic/deep-in-gsc) | Date comparisons and page-level search analysis |

## How to help

[Suggest a case](https://github.com/Rionsanfas/agentclaw-open/issues/new?template=classification.md) with two examples that differ by one buyer constraint. For instance, compare “We must self-host” with “We prefer self-hosting but can use the cloud.” Explain which decision should change and why.

See [contributing](CONTRIBUTING.md) for local checks and [project scope](PRIVACY.md#project-scope) for the boundary with the hosted service.
