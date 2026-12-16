from kidney.mcmc import run
from kidney.model_configuration import MODEL_CONFIGS
from kidney.paths import RESULTS_DIR

if __name__ == "__main__":
    run(MODEL_CONFIGS, RESULTS_DIR)
