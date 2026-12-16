import sys
import time
from datetime import datetime
from pathlib import Path

import arviz as az
import bambi as bmb
import polars as pl

from kidney.model_configuration import ModelConfig

CHAINS = 4
TUNE = 1000
DRAWS = 1000
RANDOM_SEED = 20241024
MAX_RHAT = 1.01
LOG_EVERY = 250


class RunLog:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.file = path.open("w", buffering=1)

    def write(self, message: str):
        line = f"{datetime.now():%Y-%m-%d %H:%M:%S} {message}"
        print(line, flush=True)
        self.file.write(line + "\n")


def make_progress_callback(log: RunLog):
    start = time.monotonic()
    n_divergent = dict.fromkeys(range(CHAINS), 0)

    def callback(trace, draw):
        stats = draw.stats[0]
        if not draw.tuning:
            n_divergent[draw.chain] += int(stats["diverging"])
        n_done = draw.draw_idx + 1
        if n_done % LOG_EVERY == 0 or draw.is_last:
            log.write(
                f"  chain {draw.chain}"
                f" {'warmup' if draw.tuning else 'sampling'}"
                f" {n_done}/{TUNE + DRAWS}"
                f" step_size={float(stats['step_size']):.4g}"
                f" divergences={n_divergent[draw.chain]}"
                f" elapsed={time.monotonic() - start:.0f}s"
            )

    return callback


def save_diagnostics(idata: az.InferenceData, name: str, out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    posterior = idata.posterior
    parameters = [
        v for v in posterior.data_vars if "__obs__" not in posterior[v].dims
    ]
    summary = az.summary(
        idata, var_names=parameters, kind="diagnostics", round_to="none"
    )
    summary.to_csv(out_dir / f"{name}_parameters.csv", index_label="parameter")
    stats = idata.sample_stats
    per_chain = pl.DataFrame(
        {
            "chain": stats["chain"].values,
            "divergences": stats["diverging"].sum("draw").values,
            "step_size": stats["step_size"].mean("draw").values,
            "mean_acceptance": stats["acceptance_rate"].mean("draw").values,
            "max_tree_depth": stats["tree_depth"].max("draw").values,
        }
    )
    per_chain.write_csv(out_dir / f"{name}_chains.csv")
    return {
        "divergences": int(per_chain["divergences"].sum()),
        "max_rhat": float(summary["r_hat"].max(skipna=False)),
        "min_ess_bulk": float(summary["ess_bulk"].min()),
        "min_ess_tail": float(summary["ess_tail"].min()),
    }


def fit_model(mc: ModelConfig, results_dir: Path) -> bool:
    log = RunLog(results_dir / "logs" / f"{mc.name}.log")
    log.write(
        f"{mc.name}: outcome={mc.outcome!r} target_accept={mc.target_accept}"
    )
    data = pl.read_csv(mc.csv).to_pandas()
    model = bmb.Model(
        formula=mc.formula, data=data, family=mc.family, priors=mc.priors
    )
    idata = model.fit(
        draws=DRAWS,
        tune=TUNE,
        chains=CHAINS,
        cores=CHAINS,
        blas_cores=CHAINS,
        random_seed=RANDOM_SEED,
        target_accept=mc.target_accept,
        idata_kwargs={"log_likelihood": True},
        progressbar=False,
        callback=make_progress_callback(log),
    )
    diagnostics = save_diagnostics(idata, mc.name, results_dir / "diagnostics")
    for kind in ("response", "response_params"):
        model.predict(
            idata,
            data=data,
            kind=kind,
            inplace=True,
            random_seed=RANDOM_SEED,
        )
    idata.to_netcdf(results_dir / f"idata_{mc.name}.nc")
    passed = (
        diagnostics["divergences"] == 0 and diagnostics["max_rhat"] <= MAX_RHAT
    )
    log.write(
        f"{mc.name}: {'PASSED' if passed else 'FAILED'} diagnostics "
        + " ".join(f"{k}={v:.5g}" for k, v in diagnostics.items())
    )
    return passed


def run(configs: tuple[ModelConfig, ...], results_dir: Path):
    results_dir.mkdir(parents=True, exist_ok=True)
    requested = set(sys.argv[1:])
    unknown = requested - {mc.name for mc in configs}
    if unknown:
        sys.exit(f"Unknown models: {sorted(unknown)}")
    failed = [
        mc.name
        for mc in configs
        if (not requested or mc.name in requested)
        and not fit_model(mc, results_dir)
    ]
    if failed:
        sys.exit(f"Models that failed diagnostics: {failed}")
