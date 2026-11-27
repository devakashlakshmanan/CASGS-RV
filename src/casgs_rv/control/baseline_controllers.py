
import json
from pathlib import Path

import numpy as np
import pandas as pd

from casgs_rv.core.config import (
    KP_BASE,
    KI_BASE,
    KP_MIN,
    KP_MAX,
    KI_MIN,
    KI_MAX,
    GP_MODEL_PATH,
    PSO_PARTICLES,
    PSO_ITERATIONS,
    PSO_INERTIA,
    PSO_COGNITIVE,
    PSO_SOCIAL,
    PSO_RANDOM_STATE,
    PSO_MODEL_PATH
)

from casgs_rv.simulation.simulation import simulate
from casgs_rv.evaluation.metrics import evaluate
from casgs_rv.evaluation.cost_function import calculate_cost
from casgs_rv.plant.disturbances import get_scenarios

from casgs_rv.ai.gp_model import GPCostModel
from casgs_rv.ai.candidate_selection import scenario_features


def manual_pi():

    return KP_BASE, KI_BASE


class GainScheduledPI:

    def __init__(
        self,
        dataset_path="results/training_dataset.csv"
    ):

        self.dataset = pd.read_csv(dataset_path)

        self.features = [

            "initial_load_w",
            "final_load_w",
            "grid_sag_pu",
            "noise_std_v",
            "sensor_delay_s",
            "capacitance_f"

        ]

        self.dataset = self.dataset.dropna(
            subset=self.features + [
                "kp", "ki", "cost"
            ]
        )

        self.schedule = []

        for _, group in self.dataset.groupby(
            "scenario"
        ):

            safe = group.loc[

                group["safe"]
                .astype(str)
                .str.lower()
                .eq("true")

            ]

            if safe.empty:

                continue

            best = safe.sort_values(
                "cost"
            ).iloc[0]

            self.schedule.append(best)

        self.schedule = pd.DataFrame(
            self.schedule
        )

    def select_gains(self, scenario):

        if self.schedule.empty:

            return KP_BASE, KI_BASE

        features = scenario_features(
            scenario
        )

        target = np.array([

            features[f]

            for f in self.features

        ])

        values = self.schedule[
            self.features
        ].to_numpy(dtype=float)

        scale = np.array([

            30000.0,
            30000.0,
            0.15,
            0.5,
            0.001,
            0.0006

        ])

        distance = np.linalg.norm(

            (values - target) / scale,

            axis=1

        )

        best = self.schedule.iloc[
            np.argmin(distance)
        ]

        return (

            float(best["kp"]),

            float(best["ki"])

        )


class PSOOptimizer:

    def __init__(
        self,
        particles=PSO_PARTICLES,
        iterations=PSO_ITERATIONS
    ):

        self.particles = particles

        self.iterations = iterations

        self.rng = np.random.default_rng(
            PSO_RANDOM_STATE
        )

        self.lower = np.array([
            KP_MIN, KI_MIN
        ])

        self.upper = np.array([
            KP_MAX, KI_MAX
        ])

        self.gain_range = (
            self.upper - self.lower
        )

        self.scenarios = get_scenarios()

        self.baseline = {}

        for scenario in self.scenarios:

            result = simulate(

                kp=KP_BASE,

                ki=KI_BASE,

                scenario=scenario

            )

            self.baseline[scenario.name] = (
                evaluate(result)
            )

    def decode(self, position):

        return (

            self.lower

            + position * self.gain_range

        )

    def objective(self, position):

        kp, ki = self.decode(position)

        costs = []

        for scenario in self.scenarios:

            result = simulate(

                kp=float(kp),

                ki=float(ki),

                scenario=scenario

            )

            metrics = evaluate(result)

            cost = calculate_cost(

                metrics,

                self.baseline[scenario.name],

                duration=scenario.duration

            )

            costs.append(cost)

        return float(np.mean(costs))

    def optimize(self):

        positions = self.rng.random(
            (self.particles, 2)
        )

        # Include conventional PI gains.

        positions[0] = (

            np.array([KP_BASE, KI_BASE])
            - self.lower

        ) / self.gain_range

        velocities = np.zeros_like(
            positions
        )

        personal_best = positions.copy()

        personal_cost = np.full(

            self.particles,

            np.inf

        )

        global_best = positions[0].copy()

        global_cost = np.inf

        history = []

        for iteration in range(
            self.iterations
        ):

            for i in range(
                self.particles
            ):

                cost = self.objective(
                    positions[i]
                )

                if cost < personal_cost[i]:

                    personal_cost[i] = cost

                    personal_best[i] = (
                        positions[i].copy()
                    )

                if cost < global_cost:

                    global_cost = cost

                    global_best = (
                        positions[i].copy()
                    )

            r1 = self.rng.random(
                positions.shape
            )

            r2 = self.rng.random(
                positions.shape
            )

            velocities = (

                PSO_INERTIA * velocities

                + PSO_COGNITIVE * r1
                * (personal_best - positions)

                + PSO_SOCIAL * r2
                * (global_best - positions)

            )

            velocities = np.clip(

                velocities,

                -0.2,

                0.2

            )

            positions = np.clip(

                positions + velocities,

                0.0,

                1.0

            )

            history.append(global_cost)

            print(

                f"PSO iteration "
                f"{iteration + 1}/"
                f"{self.iterations}: "
                f"Best cost = {global_cost:.6f}"

            )

        kp, ki = self.decode(global_best)

        return {

            "kp": float(kp),

            "ki": float(ki),

            "cost": float(global_cost),

            "history": history

        }


def get_pso_gains(force_retrain=False):

    path = Path(PSO_MODEL_PATH)

    if path.exists() and not force_retrain:

        with open(path, "r") as file:

            result = json.load(file)

    else:

        optimizer = PSOOptimizer()

        result = optimizer.optimize()

        path.parent.mkdir(

            parents=True,

            exist_ok=True

        )

        with open(path, "w") as file:

            json.dump(

                result,

                file,

                indent=4

            )

    return result["kp"], result["ki"]


class UnfilteredGP:

    def __init__(self):

        self.gp = GPCostModel.load(
            GP_MODEL_PATH
        )

        # All sampled gains are eligible.
        # No safe-region filtering.

        self.gains = pd.read_csv(

            "results/gain_samples.csv"

        )[["kp", "ki"]].drop_duplicates()

    def select_gains(self, scenario):

        conditions = scenario_features(
            scenario
        )

        candidates = self.gains.copy()

        for name, value in conditions.items():

            candidates[name] = value

        predictions = self.gp.predict(
            candidates
        )

        ranked = pd.concat([

            candidates.reset_index(drop=True),

            predictions.reset_index(drop=True)

        ], axis=1)

        ranked = ranked.loc[

            np.isfinite(
                ranked["predicted_cost"]
            )

        ]

        if ranked.empty:

            return KP_BASE, KI_BASE

        best = ranked.sort_values(

            "predicted_cost"

        ).iloc[0]

        return (

            float(best["kp"]),

            float(best["ki"])

        )
