# Build plan · From model output to a review decision

## 1. Fixed prediction model

Partner handoff, pages 2–3 and 6, plus the Experiment 03 converter. The reported winner is `MM_LateFusion_FullNACC_MRI`, a logistic late fusion of seven clinical, MRI and paired model branches. We only require its final named outputs. We do not assume a single fused embedding exists.

| Export label | Original positive cutoff | Status |
|---|---:|---|
| AD | 0.43 | Verify exact pathology coding against the label construction script |
| VD | 0.31 | Verify which vascular lesions qualify before naming this endpoint |
| LBD | 0.21 | Verify pathology stage and handling of unknowns |

The converter uses raw output probabilities and a floating-point threshold grid. Preserve the exported decisions. At LBD p = 0.27, a positive decision has score 0.27 even though a negative call would have higher probability. Using max(p, 1−p) here would reward the opposite decision. This issue motivates a target-only learned baseline alongside confidence.

## 2. Scientific hypothesis

Among cases with similar target confidence and decision direction, do the other two predicted probabilities help locate historical cases where the model made the same kind of mistake? Does that evidence help beyond pathology-specific support alone?

Example for an LBD-positive call. First measure proximity to patients with confirmed LBD and without LBD. Then examine past LBD-positive calls on similar profiles with similar predicted AD and VD probabilities. Count how often those previous calls were wrong. A new patient's outcomes never enter this calculation.

This is a candidate contribution. No originality, performance improvement, calibration or clinical benefit has been established.

## 3. Components in the package

| Mode | Inputs and purpose |
|---|---|
| confidence | Untrained baseline using 1 − confidence as the error score |
| target | Learn from confidence and sign of the current decision |
| context | Target signals plus the other two probabilities and their interactions with confidence |
| global | Target signals plus overall patient distance |
| support | Global signals plus pathology-specific distances and their contrast |
| context_support | Support plus predicted co-pathology context |
| history | Support plus a local error rate based on feature distance |
| context_history | Same rate as history, with context available to the error estimator |
| full | Same estimator inputs as context_history, with context also used to select historical neighbours |

**Key comparison.** Full versus context_history changes how neighbours are chosen. Full versus confidence changes several things at once. A gain there would not isolate the contribution of co-pathology context.

### Proposed defaults for v0.1

- One regularized logistic regression per target with C = 0.25, after standardizing input signals. Training target is 1 for an incorrect call and 0 otherwise. Outcome labels are only used for developing the layer.
- Reference-only medians and scales. Optional T1 and FLAIR embedding blocks use PCA capped at 24 and 12 components. Divide each block by its reference root total variance. The combined squared distance averages squared block distances. Inspect missingness and acquisition differences separately.
- Global distance is the average distance to the 10 nearest reference patients. For each pathology compute two more means among patients whose true status agrees or disagrees with the predicted call. Contrast is (opposing − supporting)/(opposing + supporting + epsilon). Larger values favour the predicted state. A rare status can have greater distances simply due to sample size.
- For historical errors, use references with the same predicted sign on this target. The full variant ranks those cases by squared feature distance plus the mean squared difference in the other two probabilities. Average the nearest 10 errors with 10 prior observations at the smoothed reference error rate for that sign. The prior is (errors+1)/(count+2). These constants are starting choices and require sensitivity checks.
- The layer rejects a missing feature schema. If an entire required block is missing at query time, or too few same-sign historical calls exist, it defers for insufficient evidence. If either pathology state lacks k reference examples it stops fitting. For incomplete FLAIR, start with a consistent reviewed set of available blocks. Do not silently encode a missing scan as a normal scan.
- A separate unlabeled policy set determines the cutoff per label, initially targeting 80% retained. Ties at the cutoff are kept together. Actual coverage may differ on future patients. This fixed policy differs from the retrospective exact-coverage sorting used in Experiment 03.

## 4. Data contract

`read_dev` returns X, Y and folds separately. Use case_id as a unique string index. X requires p_AD, p_VD, p_LBD, pred_AD, pred_VD, pred_LBD. Y has y_AD, y_VD, y_LBD. Folds and Y never go into assess. Provide named outputs, regardless of physical column order.

For real features, obtain the pre-scaling patient table and its feature dictionary, plus the optional MRI embeddings. Expected source names from the previous handoff are nacc_multimodal_master.parquet, split_manifest.json and nacc_mri_deep_embeddings.parquet. Their contents are unverified. Only include variables available at the intended prediction time. Manually review an allowlist. Exclude labels, identifiers, fold, dates of death, future visits, postmortem information and any outcome-derived variables.

The master table may include holdout patients. Request or construct an authorized DEV-only table upstream. The 336 paired DEV patients are the target pool here. The 7,842 auxiliary clinical cases do not have matched MRI in this design.

| Prefix | Example | Meaning |
|---|---|---|
| clinical__ | clinical__age | Reviewed clinical features |
| morph__ | morph__volume | Reviewed MRI morphometry features |
| t1__ | t1__0001 | Frozen T1 embedding coordinates |
| flair__ | flair__0001 | Frozen FLAIR embedding coordinates |

Only provide numeric columns from a trusted allowlist. Prefixes cannot certify provenance. Missing values are NaN. Preserve the same feature names, units and extraction version in every role. Treat supervised embeddings as fold-specific unless independently frozen.

**Important ID rule.** D0001 denotes the first dev_ids entry in the original archive. It is not a NACCID. Never assign codes by a Parquet row number. For an already verified D-code table use attach_features. For a DEV-only DataFrame indexed by NACCID, with the prefixes above, use the following in your local integration code.

```python
from neurosage import read_dev
from neurosage.adapter import map_dev_features

x, y, folds = read_dev("../experiment_03/dev_oof.csv")
# features is the reviewed DEV-only DataFrame prepared locally.
x = map_dev_features("../experiment_03/all_model_predictions.npz",
                     x, y, folds, features)
```

The helper checks folds, outcomes and probabilities in code order against the source archive before matching IDs. It reads only DEV keys. Object-array IDs require trusted_archive=True, which permits pickle loading. Use that option only for a verified trusted source. Otherwise obtain a plain ID mapping from the data owner.

## 5. Integrate the complete layer

```python
from neurosage import ReliabilityLayer

layer = ReliabilityLayer("full", k=10)
layer.fit(X_learning, y_learning, reference=(X_reference, y_reference))
layer.set_policy(X_policy, coverage=0.80)
decisions = layer.assess(X_new)
```

Use four disjoint patient roles. The reference bank supplies earlier examples and errors, learning patients train the error model, policy patients set cutoffs, and new patients receive decisions. See demo.py for runnable code. This prototype keeps fitted objects in memory. Treat them as sensitive because the bank contains patient features and outcomes.

## 6. Before any performance claim

- Verify the target derivation and timing. Confirm that predictions for every historical case came from an out-of-sample procedure, including preprocessing, all base branches and fusion. The report alone cannot establish this.
- Splitting an existing OOF table again does not guarantee independence. A base model generating one training row may have seen another row used for assessment. The global DEV thresholds were selected on DEV labels. For formal internal estimates use an outer patient split with nested training and fusion, fold-local threshold selection and disjoint reliability roles inside training, or use a truly independent evaluation cohort with a frozen pipeline.
- Keep the 84 reported test cases outside framework development. Their aggregate predictive performance has already appeared in the handoff. Document prior access. Use a new independent cohort for confirmation if test information influences design.
- In the separate evaluation project, hold predictions fixed, compare risk at matched per-label coverage, AURC, false negatives, positive coverage and patient-level review burden. Check how often a wrong label is deferred while a correct label is retained for the same patient. Use patient-level uncertainty intervals. Evaluate actual achieved coverage separately from matched-coverage ranking.
- Do not interpret scores as calibrated probabilities. Independent calibration, robustness testing, clinical review and external validation remain future work. Check participant overlap and endpoint compatibility before ADNI evaluation.
