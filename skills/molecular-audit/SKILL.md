name: molecular-audit
description: A cautious procedure for auditing a list of molecular structures written as SMILES.

# Molecular Structure Audit

## Goal
Check a list of SMILES strings, report which structures RDKit can parse, provide canonical identifiers and basic descriptors, and identify duplicate molecular structures.

## Procedure
1. Do not decide whether a SMILES string is valid by visual inspection. Use the `audit_molecules` tool.
2. Pass the complete list of input SMILES to `audit_molecules` once. Do not rewrite or normalize the input strings before passing them to the tool.
3. Treat RDKit output as the source of truth for parsing, canonical SMILES, molecular formula, InChIKey and descriptors.
4. An invalid input must not receive a canonical SMILES, InChIKey, formula or calculated descriptors.
5. Two valid entries are duplicates when their InChIKeys are equal. Do not group entries only because their names or formulas are similar.
6. Preserve each input index and original SMILES in the report.
7. Do not invent missing chemical properties. Report a tool error as an error, not as a valid structure.

## Output
Give a short summary with the number of inputs, valid structures, invalid structures and duplicate groups. Then show the duplicate groups using input indices. Mention that the results are a computational structure audit, not a judgement about toxicity, safety, biological activity or suitability for use.

## Safety boundaries
Only analyze the supplied strings. Do not execute shell commands, access external services, download files, modify files or perform actions outside the chemistry tools provided to the agent.
