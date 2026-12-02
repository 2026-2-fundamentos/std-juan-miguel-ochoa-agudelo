"""Clasifica imágenes pequeñas de dígitos manuscritos."""

from pathlib import Path
import json

import joblib
from sklearn.datasets import load_digits
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC


ACTIVITY_DIR = Path(__file__).resolve().parents[1]
SUBMISSION_DIR = ACTIVITY_DIR / "submission"


def main():
    # El repositorio no incluye imágenes; load_digits viene con scikit-learn.
    digits = load_digits()
    X_train, X_test, y_train, y_test = train_test_split(
        digits.data,
        digits.target,
        test_size=0.2,
        random_state=42,
        stratify=digits.target,
    )
    estimator = make_pipeline(
        StandardScaler(),
        SVC(kernel="rbf", C=5.0, gamma="scale"),
    )
    estimator.fit(X_train, y_train)
    predictions = estimator.predict(X_test)

    metrics = {
        "dataset": "scikit-learn load_digits (8x8 handwritten images)",
        "train_size": int(len(y_train)),
        "test_size": int(len(y_test)),
        "accuracy": float(accuracy_score(y_test, predictions)),
        "f1_macro": float(f1_score(y_test, predictions, average="macro")),
    }

    SUBMISSION_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(estimator, SUBMISSION_DIR / "estimator.pkl")
    (SUBMISSION_DIR / "metrics.json").write_text(
        json.dumps(metrics, indent=2) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
