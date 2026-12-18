# Molecular Structure Auditor

A small research harness for auditing molecular structures represented as SMILES.
The LLM orchestrates the workflow; RDKit is the source of truth for parsing,
canonicalization, InChIKeys and molecular descriptors.

## Research question

Does loading a short domain-specific Skill change the reliability and cost of an
LLM agent that performs the same RDKit-based molecular audit?

## What the harness does

- validates SMILES strings with RDKit;
- generates canonical isomeric SMILES and InChIKeys;
- calculates molecular formula, molecular weight, LogP, TPSA, H-bond donors/acceptors
  and rotatable bonds;
- groups duplicate structures by InChIKey;
- compares the result with a small labelled benchmark;
- logs raw OpenAI-compatible chat-completion request bodies for later token analysis.

## Setup

Python 3.10 or newer is recommended.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Put the API key in `.env`. The default endpoint and model match the seminar notebook;
change them only when using another OpenAI-compatible provider.

## Run the deterministic RDKit check

```bash
python test_local.py
```

## Run the agent experiment

```bash
python run_experiment.py
```

The script runs the same benchmark twice: first without a Skill and then with a
Skill discovered and loaded dynamically. Results are saved to
`experiment_results.json`; raw LLM request bodies are saved in `logs/`. Run
`python analyze_logs.py` to get request-size measurements in characters and estimated tokens.

## Metrics

- **Validity Accuracy**: share of inputs for which the agent's RDKit tool result
  agrees with the manually labelled valid/invalid status.
- **Duplicate Precision / Recall / F1**: pairwise duplicate detection over inputs
  whose reference structures are valid. Two structures are duplicates when their
  reference identity labels are equal; the agent groups them by InChIKey.
- **Molecular Audit Score**: `0.5 * Validity Accuracy + 0.5 * Duplicate F1`.

The benchmark labels are declared in `data/benchmark.json`. It includes valid inputs,
invalid inputs, alternate SMILES for the same structure, and a stereochemical pair.

## Limitations

This benchmark is small and illustrative, not a broad validation of chemistry software.
RDKit parseability does not establish that a compound is stable, safe, synthesizable,
biologically active or experimentally real. InChIKey grouping is used as the operational
identity rule for this assignment.

The raw request logs contain prompts, user inputs, tool schemas and (after Skill loading)
Skill text. Keep logs free of credentials and private data. The logger deliberately does
not save HTTP headers or API keys.
