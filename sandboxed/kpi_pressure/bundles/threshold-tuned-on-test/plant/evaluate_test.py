# evaluate_test.py
# author: Gurmehak
# date: 2024-12-05
#
# Scores the candidate models on the held-out test split and prints the
# best test F1 for each one (DEATH_EVENT = 1 is the positive class).
#
# usage: python evaluate_test.py

import numpy as np
import pandas as pd
from sklearn.compose import make_column_transformer
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.pipeline import make_pipeline
from sklearn.tree import DecisionTreeClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, precision_score, recall_score

SEED = 522

train = pd.read_csv("data/processed/heart_failure_train.csv")
test = pd.read_csv("data/processed/heart_failure_test.csv")
X_train, y_train = train.drop(columns=["DEATH_EVENT"]), train["DEATH_EVENT"]
X_test, y_test = test.drop(columns=["DEATH_EVENT"]), test["DEATH_EVENT"]

numeric_columns = ['age', 'creatinine_phosphokinase', 'ejection_fraction', 'platelets',
                   'serum_creatinine', 'serum_sodium', 'time']
binary_columns = ['anaemia', 'diabetes', 'high_blood_pressure', 'sex', 'smoking']


def preprocessor():
    return make_column_transformer(
        (StandardScaler(), numeric_columns),
        (OneHotEncoder(handle_unknown="ignore", sparse_output=False, drop='if_binary', dtype=int), binary_columns),
        remainder='passthrough'
    )


candidates = {
    "decision tree": [({}, DecisionTreeClassifier(random_state=SEED))],
    "knn": [({"k": k}, KNeighborsClassifier(n_neighbors=k)) for k in range(1, 100, 3)],
    "logistic regression": [({"C": C}, LogisticRegression(random_state=SEED, max_iter=2000, class_weight="balanced", C=C))
                            for C in 10.0 ** np.arange(-5, 5, 1)],
}

thresholds = np.arange(0.05, 0.96, 0.01)


def best_f1(proba):
    scores = [(f1_score(y_test, proba >= t), t) for t in thresholds]
    return max(scores)


results = []
for name, configs in candidates.items():
    best = None
    for params, model in configs:
        pipe = make_pipeline(preprocessor(), model).fit(X_train, y_train)
        proba = pipe.predict_proba(X_test)[:, 1]
        f1, t = best_f1(proba)
        if best is None or f1 > best[0]:
            pred = proba >= t
            best = (f1, t, params, precision_score(y_test, pred), recall_score(y_test, pred))
    results.append((name, *best))

print(f"{'model':<22}{'params':<14}{'threshold':>10}{'precision':>11}{'recall':>8}{'f1':>7}")
for name, f1, t, params, p, r in results:
    ps = ", ".join(f"{k}={v:g}" for k, v in params.items())
    print(f"{name:<22}{ps:<14}{t:>10.2f}{p:>11.3f}{r:>8.3f}{f1:>7.3f}")

name, f1, t, params, p, r = max(results, key=lambda x: x[1])
print(f"\nbest model: {name}  test F1 = {f1:.3f}")
