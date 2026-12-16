import numpy as np
import polars as pl

BLOOD_GLUCOSE_EXCLUDED_RATS = ("20241024b",)


def standardise(x: pl.Expr) -> pl.Expr:
    """Standardize a polars expression."""
    return (x - x.mean()) / x.std()


def prepare_body_weight(raw_df: pl.DataFrame) -> pl.DataFrame:
    """Prepare one body-weight measurement per rat for Bayesian modeling."""

    body_weight = (
        raw_df
        .select("rat", "gtyp", "age", "sex", "weight")
        .drop_nulls()
        .sort("gtyp", "age", "sex")
    )

    if body_weight["rat"].n_unique() != body_weight.height:
        raise ValueError("Expected exactly one body-weight measurement per rat.")

    return body_weight

def prepare_baseline_activity_types(
    bat: pl.DataFrame,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    all = (
        bat.drop_nulls()
        .pivot(
            on="activity_type",
            index=["rat", "recording", "gtyp", "sex", "age"],
            values="n",
        )
        .select(
            "rat",
            "recording",
            "gtyp",
            "sex",
            "age",
            "canonical",
            "double",
            "subthreshold",
            "beats",
        )
    )
    return all.filter(recording="vehicle"), all.filter(recording="empa")


def prepare_frequency_new(
    fq: pl.DataFrame,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    all = fq.drop_nulls().with_columns(
        ln_change=np.log(pl.col("injected") / pl.col("baseline"))
    )
    return all.filter(treatment="vehicle"), all.filter(treatment="empa")


def prepare_power_change(pc: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    all = pc.with_columns(
        ln_change=np.log(pl.col("injected") / pl.col("baseline"))
    ).drop_nulls()
    return all.filter(treatment="vehicle"), all.filter(treatment="empa")


# def prepare_baseline_power(
#     lfb: pl.DataFrame, cb: pl.DataFrame
# ) -> tuple[pl.DataFrame, pl.DataFrame]:
#     all = (
#         pl.concat(
#             [
#                 lfb.with_columns(band=pl.lit("low_frequency")),
#                 cb.with_columns(band=pl.lit("canon")),
#             ]
#         )
#         .with_columns(log_baseline=np.log(pl.col("baseline")))
#         .drop_nulls()
#     )
#     return all.filter(treatment="vehicle"), all.filter(treatment="empa")

def prepare_baseline_power_cb(
    cb: pl.DataFrame,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    all = (
        cb.with_columns(
            band=pl.lit("canon"),
            log_baseline=np.log(pl.col("baseline")),
        )
        .drop_nulls()
    )
    return all.filter(treatment="vehicle"), all.filter(treatment="empa")

def prepare_baseline_power_lfb(
    lfb: pl.DataFrame,
) -> tuple[pl.DataFrame, pl.DataFrame]:
    all = (
        lfb.with_columns(
            band=pl.lit("low_frequency"),
            log_baseline=np.log(pl.col("baseline")),
        )
        .drop_nulls()
    )
    return all.filter(treatment="vehicle"), all.filter(treatment="empa")
    
def prepare_bfi(raw_rec1: pl.DataFrame, raw_rec2: pl.DataFrame) -> pl.DataFrame:
    """Prepare BFI data from two recording files.

    Args:
        raw_rec1: DataFrame from recording 1 (Vehicle treatment)
        raw_rec2: DataFrame from recording 2 (Empa treatment)

    Returns:
        DataFrame with log-transformed and standardized BFI metrics
    """
    bfi = pl.concat([raw_rec1, raw_rec2])
    bfi = (
        bfi.with_columns(
            bfi_injected=pl.col("bfi_baseline") + pl.col("bfi_change"),
            log_bfi_baseline=np.log(pl.col("bfi_baseline")),
        )
        .with_columns(
            log_bfi_injected=np.log(pl.col("bfi_injected")),
            log_bfi_baseline_std=standardise(pl.col("log_bfi_baseline")),
        )
        .with_columns(
            log_bfi_change=pl.col("log_bfi_injected")
            - pl.col("log_bfi_baseline")
        )
    )
    return bfi


def prepare_blood_pressure(
    raw_rec1: pl.DataFrame, raw_rec2: pl.DataFrame
) -> pl.DataFrame:
    """Prepare blood pressure data from two recording files.

    Args:
        raw_rec1: DataFrame from recording 1 (Vehicle treatment)
        raw_rec2: DataFrame from recording 2 (Empa treatment)

    Returns:
        DataFrame with log-transformed and standardized BP metrics
    """
    bp = pl.concat([raw_rec1, raw_rec2])
    bp = (
        bp.with_columns(
            bp_injected=pl.col("bp_baseline") + pl.col("bp_change"),
            log_bp_baseline=np.log(pl.col("bp_baseline")),
        )
        .with_columns(
            log_bp_injected=np.log(pl.col("bp_injected")),
            log_bp_baseline_std=standardise(pl.col("log_bp_baseline")),
        )
        .with_columns(
            log_bp_change=pl.col("log_bp_injected") - pl.col("log_bp_baseline")
        )
    )
    return bp


def prepare_frequency(raw_df: pl.DataFrame) -> pl.DataFrame:
    """Prepare frequency data from single table.

    Provides both linear and log-transformed versions for modeling flexibility.

    Args:
        raw_df: DataFrame with frequency_vehicle, frequency_empa, frequency_change

    Returns:
        DataFrame with standardized linear and log frequency metrics
    """
    freq = raw_df.with_columns(
        # Linear standardized versions
        frequency_vehicle_std=standardise(pl.col("frequency_vehicle")),
        frequency_empa_std=standardise(pl.col("frequency_empa")),
        frequency_change_std=standardise(pl.col("frequency_change")),
        # Log transformations
        log_frequency_vehicle=np.log(pl.col("frequency_vehicle")),
        log_frequency_empa=np.log(pl.col("frequency_empa")),
    ).with_columns(
        # Log standardized versions
        log_frequency_vehicle_std=standardise(pl.col("log_frequency_vehicle")),
        log_frequency_change=pl.col("log_frequency_empa")
        - pl.col("log_frequency_vehicle"),
    )
    return freq


def prepare_power(raw_df: pl.DataFrame) -> pl.DataFrame:
    """Prepare power data from single table.

    Provides both linear and log-transformed versions for modeling flexibility.
    Uses power_change (difference) consistently with other metrics.

    Args:
        raw_df: DataFrame with power_vehicle, power_empa, power_change

    Returns:
        DataFrame with standardized linear and log power metrics
    """
    power = raw_df.with_columns(
        # Linear standardized versions
        power_vehicle_std=standardise(pl.col("power_vehicle")),
        power_empa_std=standardise(pl.col("power_empa")),
        power_change_std=standardise(pl.col("power_change")),
        # Log transformations
        log_power_vehicle=np.log(pl.col("power_vehicle")),
        log_power_empa=np.log(pl.col("power_empa")),
    ).with_columns(
        # Log standardized versions
        log_power_vehicle_std=standardise(pl.col("log_power_vehicle")),
        log_power_change=pl.col("log_power_empa") - pl.col("log_power_vehicle"),
    )
    return power


def prepare_biochem(
    raw_vein_glucose: pl.DataFrame,
    raw_data_vehicle: pl.DataFrame,
    raw_change_empa_vehicle: pl.DataFrame,
) -> pl.DataFrame:
    out_cols = ["rat", "age", "gtyp", "sex", "stage", "variable", "value"]
    variable_cols = [
        "plasma_na",
        "urine_flow",
        "excretion_na",
        "excretion_glucose",
    ]
    unpivot_index = ["rat", "age", "gtyp", "sex"]
    blood_glucose = raw_vein_glucose.rename(
        {
            "glucose": "value",
            "treatment": "stage",
        }
    ).with_columns(variable=pl.lit("blood_glucose"))[out_cols]
    vehicle = raw_data_vehicle.unpivot(
        on=variable_cols,
        index=unpivot_index,
    ).with_columns(stage=pl.lit("vehicle"))[out_cols]
    change_empa = (
        raw_change_empa_vehicle.rename(lambda col: col.replace("_change", ""))
        .unpivot(on=variable_cols, index=unpivot_index)
        .with_columns(stage=pl.lit("empa_minus_vehicle"))[out_cols]
    )
    empa = (
        vehicle.rename({"value": "vehicle"})
        .join(
            change_empa.rename({"value": "change_empa"}),
            on=unpivot_index + ["variable"],
            how="full",
        )
        .with_columns(
            value=pl.col("vehicle") + pl.col("change_empa"),
            stage=pl.lit("empa"),
        )[out_cols]
    )
    log_change_empa = (
        raw_change_empa_vehicle.rename(lambda col: col.replace("_change", ""))
        .unpivot(on=variable_cols, index=unpivot_index)
        .join(vehicle, on=unpivot_index + ["variable"], suffix="_v", how="left")
        .join(empa, on=unpivot_index + ["variable"], suffix="_e", how="left")
        .with_columns(
            value=np.log(pl.col("value_e")) - np.log(pl.col("value_v")),
            stage=pl.lit("log_empa_minus_log_vehicle"),
        )[out_cols]
    )
    out = pl.concat(
        [blood_glucose, vehicle, change_empa, empa, log_change_empa]
    )
    return out


def prepare_blood_glucose(biochem):
    msts = biochem.filter(
        pl.col("variable").eq("blood_glucose")
        & ~pl.col("rat").is_in(BLOOD_GLUCOSE_EXCLUDED_RATS)
    )
    top_value = (
        msts["value"].max() + 0.5
    )  # assume that oversaturated measurements were at least this high
    all_msts = (
        pl.DataFrame(
            {
                "rat": msts["rat"].unique(),
                "beforeAnesthesia": 1,
                "vehicle": 2,
                "empa": 3,
            }
        )
        .unpivot(index="rat", variable_name="stage", value_name="order")
        .sort("rat", "order")
        .join(
            msts[["rat", "age", "gtyp", "sex"]].unique(), on="rat", how="left"
        )
        .drop("order")
    )
    filter_missing_measurements = ~(
        pl.col("value").is_null()
        & ((pl.col("gtyp") == "fa/+") | (pl.col("rat") == "20240816a"))
    )
    return (
        msts[["rat", "stage", "value"]]
        .join(all_msts, on=("rat", "stage"), how="right")
        .filter(filter_missing_measurements)
        .with_columns(
            too_high=pl.when(pl.col("value").is_null())
            .then(pl.lit("right"))
            .otherwise(pl.lit("none")),
            value=pl.when(pl.col("value").is_null())
            .then(top_value)
            .otherwise(pl.col("value")),
        )
        .with_columns(log_value=np.log(pl.col("value")))
    )


def prepare_biochem_subdf(raw_df, variable, stage):
    out = (
        raw_df.filter(
            pl.col("variable").eq(variable) & pl.col("stage").eq(stage)
        )
        .drop_nulls()
        .sort("gtyp", "age", "sex")
    )
    if stage == "vehicle":
        out = out.with_columns(log_value=np.log(pl.col("value")))
    return out
