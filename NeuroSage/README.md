# NeuroSage · Reliability layer v0.1

**Today’s goal** is to understand how one patient gets three decisions. You do not need scans, a GPU, the trained bundle or a reply from your partner.

## Start here on Windows

Extract this folder as a sibling of `experiment_03` inside `NeuroSage-fresh`. Open PowerShell in this folder. With your research virtual environment active, run

```powershell
python -m pip install -r requirements.txt
python demo.py
python -m unittest discover -s tests -v
```

The demo sends the same invented patient to two versions. Read the **full** output first.

| Column | Meaning |
|---|---|
| p_present | The original model’s score for pathology present |
| pred | Its original binary call, 1 for present and 0 for absent |
| confidence | p_present for a positive call, 1 minus p_present for a negative call |
| error_score | Larger means the reliability layer ranks this call as more likely to be wrong |
| cutoff | Maximum score this label’s policy accepts |
| action | KEEP the original prediction or DEFER it for review |

**DEFER never changes a positive to a negative.** A score of 0.4 does not establish a 40% error probability. Each label has a different policy cutoff. The synthetic demonstration is a software check only.

## Connect the file you already have

```powershell
python check_dev.py ..\experiment_03\dev_oof.csv
```

Expected on the reviewed export: `PASS | 336 DEV cases | 5 folds | order AD, VD, LBD`. This verifies the layout and original cutoffs. It cannot verify how fusion was trained. If it fails, check the original export. Do not change labels to pass a check.

Optional, once the check passes, run this local demonstration.

```powershell
python walkthrough.py ..\experiment_03\dev_oof.csv
```

This fits a small context-only layer on development folds 0–2, sets cutoffs on fold 3 and assesses one **invented** query. Fold 4 is unused. No scores for real patients are printed. No evaluation, files, network calls or model updates. Treat all fitted objects as private. Never upload the data or commit it to Git.

## Build it with understanding

1. **Follow a prediction.** Read `walkthrough.py` and `neurosage/adapter.py`. Change only the fictional LBD probability from 0.27 to 0.18. Explain why the binary prediction flips at 0.21. Either call can still be deferred.
2. **Follow the reliability decision.** In `neurosage/framework.py`, read `_signals`, `fit`, `set_policy` and `assess` in that order. Find where the training target is simply “original decision was wrong”.
3. **Follow the neighbours.** In `neurosage/support.py`, compare patients with the same true pathology status to those with the same predicted status. The first group measures support. The second provides error history.
4. **Connect the real features later.** Read `DESIGN.md` before using actual clinical or MRI features. Experiments and study results belong outside this package.

The layer accepts patient-indexed data frames and returns one row per case and label. It does not run the MRI model, diagnose a patient or provide calibrated risk guarantees. See `DESIGN.md` for the proposed contribution, input contract and scientific safeguards.
