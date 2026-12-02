"""Entrena y compara modelos de regresión para MPG."""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, PolynomialFeatures, StandardScaler


ACTIVITY_DIR = Path(__file__).resolve().parents[1]
DATA_FILE = ACTIVITY_DIR / "data" / "auto_mpg.csv"
SUBMISSION_DIR = ACTIVITY_DIR / "submission"
TARGET = "MPG"
NUMERIC_FEATURES = ["Displacement", "Horsepower", "Weight", "Acceleration", "Model Year"]
CATEGORICAL_FEATURES = ["Cylinders", "Origin"]


def _make_preprocessor(flexible=False):
    numeric_steps = [("imputer", SimpleImputer(strategy="median"))]
    if flexible:
        numeric_steps.append(
            ("polynomial", PolynomialFeatures(degree=2, include_bias=False))
        )
    numeric_steps.append(("scaler", StandardScaler()))
    numeric_pipeline = Pipeline(numeric_steps)
    categorical_pipeline = Pipeline(
        [
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore")),
        ]
    )
    return ColumnTransformer(
        [
            ("numeric", numeric_pipeline, NUMERIC_FEATURES),
            ("categorical", categorical_pipeline, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )


def _metrics(y_true, y_pred):
    return {
        "rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
        "mae": float(mean_absolute_error(y_true, y_pred)),
        "r2": float(r2_score(y_true, y_pred)),
    }


def main():
    data = pd.read_csv(DATA_FILE, na_values=["?", ""])
    data[TARGET] = pd.to_numeric(data[TARGET], errors="coerce")
    data = data.dropna(subset=[TARGET])
    X = data[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
    y = data[TARGET]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    basic_preprocessor = _make_preprocessor()
    flexible_preprocessor = _make_preprocessor(flexible=True)
    basic_preprocessor.fit(X_train)
    flexible_preprocessor.fit(X_train)

    baseline = Pipeline(
        [("preprocessor", _make_preprocessor()), ("model", LinearRegression())]
    )
    flexible_linear = Pipeline(
        [("preprocessor", _make_preprocessor(flexible=True)), ("model", Ridge(alpha=1.0))]
    )
    mlp = Pipeline(
        [
            ("preprocessor", _make_preprocessor()),
            (
                "model",
                MLPRegressor(
                    hidden_layer_sizes=(64, 32),
                    max_iter=1200,
                    early_stopping=True,
                    random_state=42,
                ),
            ),
        ]
    )

    models = [
        ("linear", baseline),
        ("linear_flexible", flexible_linear),
        ("mlp", mlp),
    ]
    results = []
    for name, model in models:
        model.fit(X_train, y_train)
        results.append({"model": name, **_metrics(y_test, model.predict(X_test))})

    SUBMISSION_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(basic_preprocessor, SUBMISSION_DIR / "features_preprocessor.pkl")
    joblib.dump(
        flexible_preprocessor,
        SUBMISSION_DIR / "flexible_features_preprocessor.pkl",
    )
    joblib.dump(flexible_linear, SUBMISSION_DIR / "linear_flexible_model.pkl")
    joblib.dump(mlp, SUBMISSION_DIR / "mlp.pkl")
    pd.DataFrame(results).to_csv(SUBMISSION_DIR / "model_comparison.csv", index=False)


if __name__ == "__main__":
    main()
