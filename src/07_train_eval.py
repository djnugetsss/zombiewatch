"""
Step 7: Train the model and test it honestly.

What it does, in plain English:
  Splits the data by time so the model is always tested on years it never
  saw: train on 2012-2021, tune on 2022, test on 2023-2025. Years are
  never shuffled together.
  Trains an XGBoost model, weighted so the rare reignitions count more.
  If there are too few positives, it uses logistic regression instead.
  Then it compares the model with both baselines on the test years.

Input:  data/processed/fire_days.parquet
Output: results/metrics.json (recall, precision, PR-AUC, false alarms per
        100 fire-days, median lead time, confusion matrices, for the model
        and both baselines), plus charts in results/: confusion matrix,
        PR curve, feature importance, caught-vs-missed bar chart.
Prints: the headline numbers. Every number in the paper and video must
        come from this script's output.
Owner: Model lead.
"""

import sys


def main():
    print("[07_train_eval] Not written yet. See PLAN.md, Sun 11:30.")
    sys.exit(1)


if __name__ == "__main__":
    main()
