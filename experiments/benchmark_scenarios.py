
from dataclasses import replace

from casgs_rv.core.config import (
    BENCHMARK_SEEDS,
    BENCHMARK_DURATION_S
)

from casgs_rv.plant.disturbances import (
    DisturbanceScenario,
    get_scenarios
)


def get_benchmark_scenarios():

    scenarios = []

    # Previously defined scenarios

    for original in get_scenarios():

        for seed in BENCHMARK_SEEDS:

            scenario = replace(

                original,

                seed=seed,

                duration=BENCHMARK_DURATION_S,

                load_step_time=0.50,

                grid_sag_start=0.55

            )

            scenarios.append({

                "scenario": scenario,

                "category": "Known",

                "approval_key": original.name

            })

    # Held-out operating conditions

    held_out = [

        DisturbanceScenario(

            name="Unseen Medium Load",

            initial_load=9000,

            final_load=18000,

            capacitance=0.0018,

            noise_std=0.3

        ),

        DisturbanceScenario(

            name="Unseen Grid Dip",

            initial_load=15000,

            final_load=24000,

            grid_sag_pu=0.90,

            capacitance=0.0023

        ),

        DisturbanceScenario(

            name="Unseen Combined Conditions",

            initial_load=6000,

            final_load=21000,

            grid_sag_pu=0.90,

            noise_std=0.4,

            sensor_delay=0.0005,

            capacitance=0.0017

        )

    ]

    for original in held_out:

        for seed in BENCHMARK_SEEDS:

            scenario = replace(

                original,

                seed=seed,

                duration=BENCHMARK_DURATION_S,

                load_step_time=0.50,

                grid_sag_start=0.55

            )

            scenarios.append({

                "scenario": scenario,

                "category": "Held-out",

                "approval_key": None

            })

    return scenarios


if __name__ == "__main__":

    scenarios = get_benchmark_scenarios()

    print(

        "Total benchmark scenarios:",

        len(scenarios)

    )

    for item in scenarios:

        scenario = item["scenario"]

        print(

            scenario.name,

            "| Seed:", scenario.seed,

            "| Category:", item["category"]

        )
