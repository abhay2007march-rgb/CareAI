# CareAI educational disease model

This module trains a multiclass Logistic Regression model from the local Mendeley CSV. The dataset is synthetic; the feature is an educational ML demonstration and is not a medical diagnosis.

## Data preparation policy

- The label column is `diseases`; symptom columns are binary features.
- Reject missing or non-binary input rather than silently imputing or recoding it.
- Remove every symptom vector associated with more than one disease label. No conflicting label is selected as correct.
- Collapse all remaining identical symptom vectors to one example, which removes exact duplicate records and prevents identical vectors crossing partitions.
- Retain only diseases represented by at least **60 distinct, unambiguous symptom patterns**. A stratified 70/15/15 split then provides at least about 9 validation and 9 test patterns per retained disease. This excludes unsupported long-tail classes from this model; the app only offers classes and symptoms present in the trained artifacts.
- `VarianceThreshold` is part of the fitted scikit-learn pipeline, so constant-feature selection is learned from the training partition only.

## Train locally

From the `backend` folder, install the requirements if needed and run:

```powershell
py -3.12 -m pip install -r requirements.txt
py -3.12 -m ml.disease_prediction.train_disease_model --dataset "C:\Users\ABHAY\Downloads\Disease and symptoms dataset.csv"
```

The model, metadata, feature/class manifests, and full evaluation report are written under `backend/models/disease_prediction/`. That directory is ignored by Git. Keep the source CSV outside the project as well.

The training script reports validation and held-out test macro F1, balanced accuracy, top-3 accuracy, per-class precision/recall, and the confusion matrix. It only marks the model available when validation macro F1 and balanced accuracy are each at least 0.50, a validation-selected abstention threshold achieves at least 0.80 selective accuracy and 0.10 coverage on at least 1,000 validation examples, and Logistic Regression converges without a convergence warning. These are educational model-quality gates, not clinical criteria.

## Attribution

Stark, Bran. *Disease and symptoms dataset 2023*, Version 1, Mendeley Data, DOI: [10.17632/2cxccsxydc.1](https://doi.org/10.17632/2cxccsxydc.1), licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Adapted for an educational ML demonstration; changes made. No endorsement is implied.
