from kidney.mcmc import run
from kidney.new_model_configurations import MODEL_CONFIGS
from kidney.paths import RESULTS_DIR_NEW

if __name__ == "__main__":
    run(MODEL_CONFIGS, RESULTS_DIR_NEW)
