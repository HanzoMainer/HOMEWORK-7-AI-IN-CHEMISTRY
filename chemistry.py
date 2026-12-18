import json
from collections import defaultdict
from typing import Any

from rdkit import Chem, rdBase
from rdkit.Chem import Descriptors, rdMolDescriptors
from rdkit.Chem import inchi

MAX_BATCH_SIZE = 50
MAX_SMILES_LENGTH = 200


def inspect_smiles(smiles: str, index: int) -> dict[str, Any]:
    """Parse one SMILES and calculate deterministic RDKit identifiers/descriptors."""
    row: dict[str, Any] = {
        "index": index,
        "smiles": smiles,
        "valid": False,
        "canonical_smiles": None,
        "inchikey": None,
        "formula": None,
        "descriptors": None,
        "error": None,
    }

    if not isinstance(smiles, str):
        row["error"] = "SMILES must be a string"
        return row
    if not smiles or len(smiles) > MAX_SMILES_LENGTH:
        row["error"] = f"SMILES must contain 1-{MAX_SMILES_LENGTH} characters"
        return row

    try:
        with rdBase.BlockLogs():
            mol = Chem.MolFromSmiles(smiles)
        if mol is None:
            row["error"] = "RDKit could not parse this SMILES"
            return row

        canonical = Chem.MolToSmiles(mol, canonical=True, isomericSmiles=True)
        key = inchi.MolToInchiKey(mol)
        if not key:
            row["error"] = "RDKit could not generate an InChIKey"
            return row

        row.update({
            "valid": True,
            "canonical_smiles": canonical,
            "inchikey": key,
            "formula": rdMolDescriptors.CalcMolFormula(mol),
            "descriptors": {
                "molecular_weight": round(Descriptors.MolWt(mol), 3),
                "logp": round(Descriptors.MolLogP(mol), 3),
                "tpsa": round(rdMolDescriptors.CalcTPSA(mol), 3),
                "h_bond_donors": int(rdMolDescriptors.CalcNumHBD(mol)),
                "h_bond_acceptors": int(rdMolDescriptors.CalcNumHBA(mol)),
                "rotatable_bonds": int(rdMolDescriptors.CalcNumRotatableBonds(mol)),
            },
            "error": None,
        })
    except Exception as exc:
        row["error"] = f"RDKit error: {type(exc).__name__}"

    return row


def audit_molecules(smiles_list: list[str]) -> dict[str, Any]:
    """Audit a batch of SMILES and group valid structures by InChIKey."""
    if not isinstance(smiles_list, list):
        raise TypeError("smiles_list must be a list of strings")
    if len(smiles_list) > MAX_BATCH_SIZE:
        raise ValueError(f"A batch may contain at most {MAX_BATCH_SIZE} SMILES")

    records = [inspect_smiles(smiles, i + 1) for i, smiles in enumerate(smiles_list)]
    groups: dict[str, list[int]] = defaultdict(list)
    for record in records:
        if record["valid"]:
            groups[record["inchikey"]].append(record["index"])

    duplicate_groups = [
        {"inchikey": key, "indices": indices}
        for key, indices in groups.items()
        if len(indices) > 1
    ]

    valid_count = sum(1 for row in records if row["valid"])
    return {
        "records": records,
        "duplicate_groups": duplicate_groups,
        "summary": {
            "total": len(records),
            "valid": valid_count,
            "invalid": len(records) - valid_count,
            "duplicate_groups": len(duplicate_groups),
        },
    }


def audit_molecules_json(smiles_list: list[str]) -> str:
    return json.dumps(audit_molecules(smiles_list), ensure_ascii=False, indent=2)
