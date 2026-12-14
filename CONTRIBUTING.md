# Contributing

Try the offline demo and run `python3 -m unittest discover -s tests -v` from the project root. No API key is required.

For a classification error, include a fictional question, answer, target and expected label with a supporting quote. A particularly useful contribution is a pair of answers where a small wording change alters the correct label. See [the rubric](RUBRIC.md).

For a pull request, describe the behavior, add a regression test and compare `python3 agentclaw.py evaluate` before and after. Explain any changed predictions. Keep published datasets immutable. Propose new cases in a separate file for review and use IDs independent of label or position.

Use synthetic or authorized data. Remove credentials and personal or customer details. Contributions are covered by the repository's MIT license. Follow the [code of conduct](CODE_OF_CONDUCT.md).
