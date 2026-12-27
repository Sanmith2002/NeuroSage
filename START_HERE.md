# NeuroSage | Your first session together

One teammate predicts three outcomes. The other decides which predictions to keep.
Both of you check what happened using the answer key.

## First 10 minutes

1. Open predictions.csv. Read only S01. A 1 means present and a 0 means absent.
2. Try to guess which of the three decisions the script will defer.
3. Open PowerShell in this folder. Run `python start.py` with Python 3.9 or newer.
4. Find S01, then S02. Explain why a wrong prediction survived.

All five cases are fictional. The script trains nothing and needs no packages.

## What happened?

The model's probability concerns presence. S01 has a vascular probability of 9%.
It predicts absence, so its confidence in that decision is 91%.
For each pathology the script keeps the four most confident decisions out of five.
That is 80% coverage. It reads outcomes.csv only after choosing what to keep.

S01 has two decisions kept and one deferred. S02 has a 91% Lewy body prediction
that is wrong and survives. Among the four retained Lewy body decisions, one is
wrong. That makes the error rate 1/4 or 25%. These numbers teach the calculation.
They tell us nothing about NACC performance.

Try changing KEEP_PERCENT from 80 to 100 in start.py. Does the error count go
up? Does the error rate always move the same way? Look at ADNC in particular.
At 80%, a correct ADNC prediction was deferred.

## Split the next hour

**Model teammate** — Make a small table of available NACC patients. Count unique
people with clinical data, then with a matched MRI, then with known outcomes for
all three targets. Count positives, negatives and unknowns for each. Record the
exact variables and rules used to define AD neuropathologic change (ADNC), Lewy
body pathology and vascular brain injury. Check what y_AD, y_LBD and y_VD mean
before mapping them. A vascular risk factor alone does not define a pathology.

**Reliability teammate** — Read select() and evaluate() in start.py. Write down
what each needs. Explain 1/4 on paper. Keep this rule as the first comparison.

**Together** — Agree on the two CSV layouts in this folder. Each row represents
one person at one agreed prediction time. p_ is the probability of presence,
pred_ is the model's actual binary decision, y_ is the observed outcome. Keep
the model's own verified decision thresholds. A deferred prediction is undecided,
never a negative diagnosis. The exercise expects complete labels. Leave missing
labels unknown and exclude them per target when adapting to actual data.

## First real test

Use an approved local workspace. Keep patient rows and identifiers out of Git
and chat. Record the model version, participant splits, feature dates, target
definitions, calibration and decision thresholds. Verify that the predictions
match the original inference code. The saved model alone cannot establish this.

Start on NACC development patients unseen by the predictor and its calibration
and threshold fitting. If reusing cross-validation predictions, each person needs
a prediction from a model and preprocessing fitted without that person. Averaging
all five folds for training patients can leak information. Keep repeated visits
of one person together. If provenance is unclear, train a small tabular baseline
on a documented split. Reserve the final test participants and ADNI for later.

First measure errors among retained predictions for each target. Then compare
confidence alone with a rule that also uses the other two predicted probabilities.
Develop that rule using separate historical errors and evaluate on fresh patients
at the same coverage. Never use the new patient's true outcomes as inputs.
Later, ask for feature vectors if you want to test similarity to past patients.

This example ranks a whole batch. A single-patient system needs thresholds fixed
on separate development data. Nothing here is a validated clinical decision rule.
