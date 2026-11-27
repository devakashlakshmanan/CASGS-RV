
import numpy as np
import pandas as pd

from scipy.stats import qmc

from casgs_rv.core.config import (
    KP_MIN,
    KP_MAX,
    KI_MIN,
    KI_MAX,
    KP_BASE,
    KI_BASE,
    N_GAIN_SAMPLES,
    LHS_SEED
)


def generate_gain_samples(
    n_samples=N_GAIN_SAMPLES,
    seed=LHS_SEED,
    include_baseline=True
):

    # Create a two-dimensional LHS sampler
    sampler = qmc.LatinHypercube(
        d=2,
        seed=seed
    )

    # Generate samples between 0 and 1
    unit_samples = sampler.random(
        n=n_samples
    )

    # Define actual gain boundaries
    lower_bounds = [
        KP_MIN,
        KI_MIN
    ]

    upper_bounds = [
        KP_MAX,
        KI_MAX
    ]

    # Scale samples to actual gain values
    gain_samples = qmc.scale(
        unit_samples,
        lower_bounds,
        upper_bounds
    )

    # Create sample dataset
    df = pd.DataFrame(
        gain_samples,
        columns=["kp", "ki"]
    )

    df["source"] = "LHS"

    # Include conventional baseline gains
    if include_baseline:

        baseline = pd.DataFrame([{

            "kp": KP_BASE,

            "ki": KI_BASE,

            "source": "Baseline"

        }])

        df = pd.concat(
            [baseline, df],
            ignore_index=True
        )

    # Assign unique gain identifiers
    df.insert(
        0,
        "gain_id",
        np.arange(len(df))
    )

    return df


# Independent module test
if __name__ == "__main__":

    samples = generate_gain_samples()

    print("=" * 55)
    print("CASGS-RV - Latin Hypercube Sampling")
    print("=" * 55)

    print(samples.head(10))

    print(
        "\nTotal gain combinations:",
        len(samples)
    )

    print(
        "Kp range:",
        samples["kp"].min(),
        "to",
        samples["kp"].max()
    )

    print(
        "Ki range:",
        samples["ki"].min(),
        "to",
        samples["ki"].max()
    )
