# Kidney analysis

To reproduce the analysis:

1. install [uv](https://docs.astral.sh/uv/getting-started/installation/)
2. `sh run_analysis.sh`

This will perform data preparation (`scripts/prepare_data.py`), MCMC (`scripts/run_mcmc.py` and `scripts/run_mcmc_new.py`, which save fits to `results/`) and then execute the analysis notebooks in `notebooks/` in place, writing figures to `plots/`. See `run_analysis.sh` for the list of notebooks.

Rat 20241024b received empagliflozin during the first recording, unlike all other rats, so it is excluded from the raw data used here (see `notebooks/remove_20241024b_from_raw_data.ipynb`; the unfiltered data are in `data/_raw_with_1024b`).
