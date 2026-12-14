# AgentClaw Recommendation Benchmark

Test whether a classifier can tell when an AI answer mentions, shortlists, recommends, or advises against a product for a specific buying decision.

The v0.2.0 dataset has 30 authored cases covering five labels. Each case gives the original buying question, the answer, a target brand with optional aliases, the expected label, and the exact supporting text when the answer names the brand. The scenarios and product claims are fictional. The cases are public development examples, so scores support debugging and regression checks. They do not establish performance on unseen answers or measure how often a real brand is recommended.

## Run the benchmark

Use Python 3.9 or newer from the repository root. The scorer uses only the Python standard library.

```sh
python3 benchmark.py validate
python3 benchmark.py export > inputs.jsonl
python3 examples/name_match.py < inputs.jsonl > predictions.jsonl
python3 benchmark.py score predictions.jsonl
python3 benchmark.py score predictions.jsonl --json
```

The example classifier matches brand names and aliases. It demonstrates the input and output format and intentionally cannot identify a shortlist or recommendation.

## Score your own classifier

1. Export the inputs using the commands above. Have your classifier read the question, answer, brand, and aliases.
2. Write one JSON object per line using the input ID and one label from the [rubric](RUBRIC.md).

   ```json
   {"id":"0d01c27c3006","label":"absent"}
   ```

3. Pass the completed JSONL file to the scorer. It requires a prediction for every ID and rejects duplicate and unknown IDs.

The report includes accuracy, per-label precision and recall, and macro F1 averaged across labels represented in the reference set. The JSON report also includes a confusion matrix and mismatches with the reference rationale and answer excerpt. The score evaluates labels only.

To use a different dataset in the same format, pass `--dataset path/to/cases.jsonl` before the command name.
