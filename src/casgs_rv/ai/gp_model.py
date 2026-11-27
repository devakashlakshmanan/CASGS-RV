
from pathlib import Path

import time
import joblib
import numpy as np
import pandas as pd

from sklearn.preprocessing import StandardScaler

from sklearn.model_selection import GroupShuffleSplit

from sklearn.gaussian_process import (
    GaussianProcessRegressor
)

from sklearn.gaussian_process.kernels import (
    ConstantKernel,
    Matern,
    WhiteKernel
)

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score
)

from casgs_rv.core.config import (
    GP_FEATURES,
    GP_RANDOM_STATE,
    GP_TEST_SIZE,
    GP_ALPHA,
    GP_RESTARTS,
    GP_MODEL_PATH
)


class GPCostModel:

    def __init__(self):

        self.features = list(GP_FEATURES)

        self.scaler = StandardScaler()

        self.model = None

        self.is_trained = False

        self.feature_min = None
        self.feature_max = None

    def build_model(self):

        # Matern kernel models nonlinear
        # gain-performance relationships

        kernel = (

            ConstantKernel(
                1.0,
                (1e-3, 1e3)
            )

            * Matern(

                length_scale=np.ones(
                    len(self.features)
                ),

                length_scale_bounds=(
                    1e-2,
                    1e3
                ),

                nu=2.5

            )

            + WhiteKernel(

                noise_level=1e-3,

                noise_level_bounds=(
                    1e-8,
                    1.0
                )

            )

        )

        return GaussianProcessRegressor(

            kernel=kernel,

            alpha=GP_ALPHA,

            normalize_y=True,

            n_restarts_optimizer=GP_RESTARTS,

            random_state=GP_RANDOM_STATE

        )

    def train(self, dataset_path):

        start_time = time.perf_counter()

        # Load simulation dataset
        df = pd.read_csv(dataset_path)

        required_columns = (
            self.features
            + ["cost", "gain_id"]
        )

        missing = [

            col

            for col in required_columns

            if col not in df.columns

        ]

        if missing:

            raise ValueError(
                f"Missing columns: {missing}"
            )

        # Remove invalid records
        df = df.replace(
            [np.inf, -np.inf],
            np.nan
        )

        df = df.dropna(
            subset=required_columns
        ).reset_index(drop=True)

        if (df["cost"] < 0).any():

            raise ValueError(
                "Performance cost cannot be negative."
            )

        if df["gain_id"].nunique() < 5:

            raise ValueError(
                "Insufficient distinct gain pairs."
            )

        # Extract input features
        X = df[self.features]

        # Original performance cost
        y = df["cost"].to_numpy()

        # Log transformation reduces
        # extreme penalty-value influence
        y_log = np.log1p(y)

        # Group by gain pair to avoid leakage
        groups = df["gain_id"]

        splitter = GroupShuffleSplit(

            n_splits=1,

            test_size=GP_TEST_SIZE,

            random_state=GP_RANDOM_STATE

        )

        train_idx, test_idx = next(

            splitter.split(
                X,
                y_log,
                groups
            )

        )

        X_train = X.iloc[train_idx]
        X_test = X.iloc[test_idx]

        y_train = y_log[train_idx]
        y_test = y[test_idx]

        # Fit scaler using training data only
        X_train_scaled = (
            self.scaler.fit_transform(
                X_train
            )
        )

        X_test_scaled = (
            self.scaler.transform(
                X_test
            )
        )

        # Store training-domain boundaries
        self.feature_min = X_train.min()
        self.feature_max = X_train.max()

        # Build Gaussian Process model
        self.model = self.build_model()

        print("\nTraining Gaussian Process...")

        print(
            "Training records:",
            len(train_idx)
        )

        print(
            "Testing records:",
            len(test_idx)
        )

        print(
            "Training gain pairs:",
            groups.iloc[train_idx].nunique()
        )

        print(
            "Testing gain pairs:",
            groups.iloc[test_idx].nunique()
        )

        # Train model
        self.model.fit(
            X_train_scaled,
            y_train
        )

        self.is_trained = True

        # Predict log-transformed cost
        mean_log, std_log = (
            self.model.predict(

                X_test_scaled,

                return_std=True

            )
        )

        # Convert central prediction
        # back to original cost scale
        predicted_cost = np.maximum(

            0.0,

            np.expm1(mean_log)

        )

        # Approximate 95% predictive interval
        lower = np.maximum(

            0.0,

            np.expm1(
                mean_log - 1.96 * std_log
            )

        )

        upper = np.maximum(

            0.0,

            np.expm1(
                mean_log + 1.96 * std_log
            )

        )

        # Evaluate prediction performance
        mae = mean_absolute_error(

            y_test,

            predicted_cost

        )

        rmse = np.sqrt(

            mean_squared_error(

                y_test,

                predicted_cost

            )

        )

        r2 = r2_score(

            y_test,

            predicted_cost

        )

        coverage = np.mean(

            (y_test >= lower)

            & (y_test <= upper)

        )

        elapsed_time = (
            time.perf_counter()
            - start_time
        )

        # Store test predictions
        prediction_df = (
            df.iloc[test_idx].copy()
        )

        prediction_df["actual_cost"] = y_test

        prediction_df["predicted_cost"] = (
            predicted_cost
        )

        prediction_df["uncertainty_log"] = (
            std_log
        )

        prediction_df["lower_95"] = lower
        prediction_df["upper_95"] = upper

        prediction_df["absolute_error"] = (
            np.abs(
                y_test - predicted_cost
            )
        )

        return {

            "mae": float(mae),

            "rmse": float(rmse),

            "r2": float(r2),

            "coverage_95":
                float(coverage),

            "training_records":
                len(train_idx),

            "testing_records":
                len(test_idx),

            "training_time_s":
                elapsed_time,

            "kernel":
                str(self.model.kernel_),

            "predictions":
                prediction_df

        }

    def predict(self, input_data):

        if not self.is_trained:

            raise RuntimeError(
                "GP model has not been trained."
            )

        if isinstance(input_data, dict):

            input_data = pd.DataFrame(
                [input_data]
            )

        X = input_data[
            self.features
        ].copy()

        if not np.isfinite(
            X.to_numpy(dtype=float)
        ).all():

            raise ValueError(
                "Invalid AI input features."
            )

        # Basic training-domain check
        out_of_domain = (

            (X < self.feature_min - 1e-12)

            | (X > self.feature_max + 1e-12)

        ).any(axis=1).to_numpy()

        X_scaled = (
            self.scaler.transform(X)
        )

        mean_log, std_log = (
            self.model.predict(

                X_scaled,

                return_std=True

            )
        )

        predicted_cost = np.maximum(

            0.0,

            np.expm1(mean_log)

        )

        lower = np.maximum(

            0.0,

            np.expm1(
                mean_log - 1.96 * std_log
            )

        )

        upper = np.maximum(

            0.0,

            np.expm1(
                mean_log + 1.96 * std_log
            )

        )

        return pd.DataFrame({

            "predicted_cost":
                predicted_cost,

            "mean_log":
                mean_log,

            "uncertainty_log":
                std_log,

            "lower_95":
                lower,

            "upper_95":
                upper,

            "out_of_domain":
                out_of_domain

        })

    def save(self, path=GP_MODEL_PATH):

        if not self.is_trained:

            raise RuntimeError(
                "Cannot save an untrained model."
            )

        path = Path(path)

        path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        # Save model and preprocessing together
        bundle = {

            "model": self.model,

            "scaler": self.scaler,

            "features": self.features,

            "feature_min": self.feature_min,

            "feature_max": self.feature_max

        }

        joblib.dump(
            bundle,
            path
        )

        print(
            f"\nModel saved to: {path}"
        )

    @classmethod
    def load(cls, path=GP_MODEL_PATH):

        bundle = joblib.load(path)

        instance = cls()

        instance.model = bundle["model"]

        instance.scaler = bundle["scaler"]

        instance.features = bundle["features"]

        instance.feature_min = (
            bundle["feature_min"]
        )

        instance.feature_max = (
            bundle["feature_max"]
        )

        instance.is_trained = True

        return instance
