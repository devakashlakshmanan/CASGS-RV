
# CASGS-RV - System Configuration

# EV charger parameters
P_RATED = 30000.0       # Rated power (W)
V_REF = 800.0           # Reference DC-link voltage (V)
C_NOMINAL = 0.002      # Capacitance (F)
TAU = 0.001            # Current-loop time constant (s)

# Baseline PI controller gains
KP_BASE = 1.0
KI_BASE = 250.0

# Current constraint
I_MAX = 45.0           # Maximum current (A)

# Voltage regulation limits (+/- 5%)
V_MIN = 0.95 * V_REF
V_MAX = 1.05 * V_REF

# Hard-trip limits (+/- 10%)
V_TRIP_MIN = 0.90 * V_REF
V_TRIP_MAX = 1.10 * V_REF

# Settling-time tolerance (+/- 2%)
SETTLING_TOL = 0.02

# Simulation settings
DT = 0.0001            # Sampling interval (s)
T_END = 0.1            # Simulation duration (s)


# ==========================================
# CASGS-RV - Gain Search Configuration
# ==========================================

# Exploratory gain search boundaries
KP_MIN = 0.1
KP_MAX = 3.0

KI_MIN = 25.0
KI_MAX = 1000.0

# Latin Hypercube Sampling
N_GAIN_SAMPLES = 100
LHS_SEED = 42

# Performance cost weights
W_IAE = 0.30
W_SETTLING = 0.25
W_OVERSHOOT = 0.25
W_CURRENT = 0.20

# Constraint violation penalty
LAMBDA_PENALTY = 10.0

# Normalization safeguards
IAE_FLOOR = 1e-4
SETTLING_FLOOR_MS = 1.0
OVERSHOOT_FLOOR_V = 0.5

# Additional penalty for hard trips
TRIP_PENALTY = 100.0


# ==========================================
# CASGS-RV - Gaussian Process Configuration
# ==========================================

# Reproducibility
GP_RANDOM_STATE = 42

# Training and testing split
GP_TEST_SIZE = 0.20

# Gaussian Process parameters
GP_ALPHA = 1e-6
GP_RESTARTS = 1

# Candidate uncertainty penalty
GP_BETA = 1.0

# Number of shortlisted candidates
TOP_CANDIDATES = 5

# AI model input features
GP_FEATURES = [

    "kp",
    "ki",

    "initial_load_w",
    "final_load_w",

    "grid_sag_pu",

    "noise_std_v",
    "sensor_delay_s",

    "capacitance_f",

    "load_step_time_s",
    "load_ramp_time_s",

    "grid_sag_start_s",
    "grid_sag_duration_s",

    "duration_s"
]

# Model storage location
GP_MODEL_PATH = "models/gp_cost_model.joblib"


# ==========================================
# CASGS-RV - Gate 1 Configuration
# ==========================================

# Gain matching tolerance
GATE1_MATCH_TOL = 1e-8

# Maximum normalized projection distance
GATE1_MAX_PROJECTION_DISTANCE = 0.05

# Enable projection onto verified gains
GATE1_ALLOW_PROJECTION = True

# Offline gain evaluation datasets
SAFE_GAIN_PATH = "results/safe_gains.csv"

UNSAFE_GAIN_PATH = "results/unsafe_gains.csv"

# Gate 1 audit log
GATE1_LOG_PATH = "results/gate1_audit_log.csv"


# ==========================================
# CASGS-RV - Gate 2 Configuration
# ==========================================

# Overall certainty threshold
GATE2_CERTAINTY_THRESHOLD = 0.70

# GP uncertainty reference (log-cost space)
GP_UNCERTAINTY_REFERENCE = 0.50

# Normalized distance reference
REGION_DISTANCE_REFERENCE = 0.05

# Sensor health references
SENSOR_NOISE_REFERENCE = 2.0

SENSOR_DELAY_REFERENCE = 0.005

SENSOR_AGE_REFERENCE = 0.005

SENSOR_RESIDUAL_REFERENCE = 10.0

# Sensor measurement validity boundaries
SENSOR_VOLTAGE_MIN = V_TRIP_MIN

SENSOR_VOLTAGE_MAX = V_TRIP_MAX

# Gate 2 audit log
GATE2_LOG_PATH = "results/gate2_audit_log.csv"


# ==========================================
# CASGS-RV - RLS Configuration
# ==========================================

RLS_INITIAL_C = C_NOMINAL

# Physical estimator boundaries
RLS_C_MIN = 0.50 * C_NOMINAL
RLS_C_MAX = 1.50 * C_NOMINAL

# Forgetting factor
RLS_FORGETTING_FACTOR = 0.995

# Initial covariance in normalized space
RLS_INITIAL_COVARIANCE = 100.0

# Measurement window duration
RLS_WINDOW_S = 0.005

# Minimum voltage excitation
RLS_MIN_DELTA_V = 2.0

# Minimum accepted estimation updates
RLS_MIN_UPDATES = 3

# Convergence assessment
RLS_STABILITY_WINDOW = 3
RLS_STABILITY_TOL = 0.03

# Maximum normalized covariance
RLS_MAX_COVARIANCE = 0.10

# Maximum relative model residual
RLS_MAX_RELATIVE_RESIDUAL = 0.15

# Maximum estimation error for test evaluation
RLS_TEST_ERROR_LIMIT = 0.10


# ==========================================
# CASGS-RV - Gate 3 Configuration
# ==========================================

# Digital twin trust thresholds
TWIN_MAX_RMSE_V = 2.0
TWIN_MAX_ERROR_V = 8.0

# Capacitance robustness variation
REPLAY_C_VARIATION = 0.15

# Additional noise seeds
REPLAY_NOISE_SEEDS = [42, 123, 456]

# Minimum required cost improvement
REPLAY_MIN_IMPROVEMENT_PCT = 1.0

# Numerical protection
REPLAY_COST_EPSILON = 1e-8

# Maximum age of last accepted RLS update
RLS_MAX_ESTIMATE_AGE_S = 0.25

# Maximum candidates tested per scenario
REPLAY_MAX_CANDIDATES = 3

# Audit log
GATE3_LOG_PATH = "results/gate3_audit_log.csv"


# ==========================================
# CASGS-RV - Gain Deployment Configuration
# ==========================================

# Supervisory gain update interval
GAIN_UPDATE_INTERVAL_S = 0.010

# Maximum gain changes per second
KP_RATE_LIMIT = 5.0
KI_RATE_LIMIT = 2000.0

# Numerical tolerances
GAIN_MATCH_TOL = 1e-8
BUMPLESS_TOL_A = 1e-8

# Deploy only near the reference voltage
DEPLOYMENT_MAX_ERROR_V = 16.0

# Minimum interval of stable operation
DEPLOYMENT_STABLE_TIME_S = 0.020

# Gain deployment audit log
DEPLOYMENT_LOG_PATH = (
    "results/gain_deployment_log.csv"
)


# ==========================================
# CASGS-RV - Runtime Safety Configuration
# ==========================================

# Persistent voltage violation duration
VOLTAGE_VIOLATION_TIME_S = 0.005

# Oscillation detection
OSCILLATION_WINDOW_S = 0.050
OSCILLATION_MAX_PP_V = 20.0
OSCILLATION_MIN_CROSSINGS = 4
OSCILLATION_DEADBAND_V = 2.0

# Healthy operation confirmation
HEALTHY_CONFIRMATION_S = 0.100

# Recovery timeout
RECOVERY_TIMEOUT_S = 0.200

# Current measurement tolerance
CURRENT_SAFETY_TOL_A = 0.1

# Designated conventional fallback gains
FALLBACK_KP = KP_BASE
FALLBACK_KI = KI_BASE

# Runtime audit log
RUNTIME_LOG_PATH = (
    "results/runtime_safety_log.csv"
)


# ==========================================
# CASGS-RV - Performance Evaluation
# ==========================================

BENCHMARK_SEEDS = [42, 123, 2026]

BENCHMARK_DURATION_S = 0.80

BENCHMARK_DEPLOYMENT_TIME_S = 0.10

# Particle Swarm Optimization
PSO_PARTICLES = 12
PSO_ITERATIONS = 10

PSO_INERTIA = 0.7
PSO_COGNITIVE = 1.5
PSO_SOCIAL = 1.5

PSO_RANDOM_STATE = 42

PSO_MODEL_PATH = "models/pso_gains.json"

# Benchmark output directory
BENCHMARK_OUTPUT_DIR = "results/benchmark"

# ==========================================
# Refined CASGS-RV configuration
# ==========================================

STARTUP_KP = 1.763327911517661
STARTUP_KI = 114.47807427060941

FALLBACK_KP = STARTUP_KP
FALLBACK_KI = STARTUP_KI

REFINED_SAFE_GAIN_PATH = (
    "results/refined/safe_gains.csv"
)

REFINED_UNSAFE_GAIN_PATH = (
    "results/refined/unsafe_gains.csv"
)

REFINED_GP_MODEL_PATH = (
    "models/gp_refined_model.joblib"
)

REFINED_CONNECTED_GAIN_PATH = (
    "results/refined/connected_gains.csv"
)

# ==========================================
# STEP 13B.4C - REFINED RLS ESTIMATION
# ==========================================

RLS_REFINED_STRIDE_S = 0.001

RLS_VALIDATION_SEEDS = [42, 123, 456]

RLS_VALIDATION_DELAYS = [
    0.0,
    0.0005,
    0.001
]

RLS_REFINED_OUTPUT_DIR = (
    "results/refined/rls"
)

# ==========================================
# STEP 13B.4D - NOISE ROBUST RLS
# ==========================================

RLS_FILTER_WINDOW_S = 0.001

RLS_ROBUST_OUTPUT_DIR = (
    "results/refined/rls_robust"
)

# ==========================================
# STEP 13B.5A - INDEPENDENT RLS VALIDATION
# ==========================================

RLS_INDEPENDENT_MAX_RESIDUAL = 0.15

RLS_INDEPENDENT_MIN_WINDOWS = 2

RLS_INDEPENDENT_WINDOW_S = 0.005

RLS_INDEPENDENT_SEEDS = [2026, 2027, 2028]

RLS_INDEPENDENT_OUTPUT_DIR = (
    "results/refined/independent_validation"
)

# ==========================================
# STEP 13B.5B - AUTONOMOUS AI APPROVAL
# ==========================================

AI_IDENTIFICATION_DURATION_S = 0.100

AI_VALIDATION_DURATION_S = 0.100

AI_REPLAY_EVENT_DURATION_S = 0.300

AI_APPROVAL_MAX_CANDIDATES = 5

AI_APPROVAL_OUTPUT_DIR = (
    "results/refined/autonomous_approval"
)

# ==========================================
# STEP 13B.5C - END-TO-END VALIDATION
# ==========================================

E2E_DURATION_S = 0.80

E2E_DEPLOYMENT_TIME_S = 0.10

E2E_DISTURBANCE_TIME_S = 0.50

E2E_GRID_SAG_TIME_S = 0.55

E2E_TEST_SEEDS = [2029, 2030, 2031]

E2E_OUTPUT_DIR = (
    "results/refined/end_to_end"
)

# ==========================================
# STEP 13B.6A - FINAL COMPARATIVE BENCHMARK
# ==========================================

FINAL_BENCHMARK_SEEDS = [2032, 2033, 2034]

FINAL_BENCHMARK_OUTPUT_DIR = (
    "results/refined/final_benchmark"
)

FINAL_BENCHMARK_DURATION_S = 0.80

FINAL_BENCHMARK_LOAD_TIME_S = 0.50

FINAL_BENCHMARK_GRID_TIME_S = 0.55

FINAL_BENCHMARK_DEPLOYMENT_TIME_S = 0.10

REFINED_TRAINING_DATA_PATH = (
    "results/refined/training_dataset.csv"
)

REFINED_GAIN_SAMPLES_PATH = (
    "results/refined/gain_samples.csv"
)

# ==========================================
# STEP 13B.6B & 13B.6C
# ABLATION AND FINAL PERFORMANCE REPORT
# ==========================================

ABLATION_TOP_CANDIDATES = 3

ABLATION_VALIDATION_SEEDS = [2035, 2036]

ABLATION_MIN_IMPROVEMENT_PCT = 1.0

ABLATION_OUTPUT_DIR = (
    "results/refined/ablation"
)

FINAL_REPORT_OUTPUT_DIR = (
    "results/refined/final_report"
)