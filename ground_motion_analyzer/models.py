"""Data models produced by the ground-motion analysis."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd
from scipy.fft import rfft, rfftfreq
from scipy.signal import detrend as scipy_detrend
from scipy.signal import resample_poly, welch


def _validate_spectral_inputs(
    values: np.ndarray,
    *,
    time_increment: float,
    component_names: Sequence[object],
    analysis_name: str,
) -> tuple[np.ndarray, float]:
    signal_values = np.asarray(values, dtype=float)
    if signal_values.ndim == 1:
        signal_values = signal_values[:, np.newaxis]
    if signal_values.ndim != 2 or len(signal_values) < 2:
        raise ValueError(
            f"At least two signal samples are required for the {analysis_name}."
        )
    if signal_values.shape[1] != len(component_names):
        raise ValueError("Each signal component must have a name.")
    if not np.isfinite(time_increment) or time_increment <= 0:
        raise ValueError("Time increment must be a positive finite value.")
    return signal_values, float(time_increment)


def preprocess_signal(
    values: np.ndarray,
    *,
    demean: bool = True,
    detrend: bool = False,
) -> np.ndarray:
    """Return signal values with the selected baseline corrections applied."""
    processed = np.asarray(values, dtype=float).copy()
    if processed.ndim not in {1, 2}:
        raise ValueError("Signal data must be one- or two-dimensional.")

    if demean:
        processed -= np.mean(processed, axis=0)
    if detrend:
        processed = scipy_detrend(processed, axis=0, type="linear")

    return processed


def create_fourier_data(
    values: np.ndarray,
    *,
    time_increment: float,
    component_names: Sequence[object],
    max_samples: int | None = None,
) -> pd.DataFrame:
    """Return one-sided FFT magnitudes."""
    signal_values, time_increment = _validate_spectral_inputs(
        values,
        time_increment=time_increment,
        component_names=component_names,
        analysis_name="FFT",
    )

    if max_samples is not None:
        if (
            isinstance(max_samples, bool)
            or not isinstance(max_samples, (int, np.integer))
            or max_samples < 2
        ):
            raise ValueError("Preview sample limit must be an integer of at least two.")
        if len(signal_values) > max_samples:
            factor = (len(signal_values) + max_samples - 1) // max_samples
            # Anti-alias before reducing samples.
            signal_values = resample_poly(signal_values, 1, factor, axis=0)
            time_increment *= factor

    sample_count = len(signal_values)
    frequencies = rfftfreq(sample_count, d=time_increment)
    magnitudes = np.abs(rfft(signal_values, axis=0, workers=-1)) / sample_count

    columns = {"Frequency (Hz)": frequencies}
    for index, component_name in enumerate(component_names):
        columns[f"{component_name} FFT Magnitude"] = magnitudes[:, index]
    return pd.DataFrame(columns)


def create_psd_data(
    values: np.ndarray,
    *,
    time_increment: float,
    component_names: Sequence[object],
    nperseg: int | None = None,
) -> pd.DataFrame:
    """Return one-sided Power Spectral Density using Welch's method."""
    signal_values, time_increment = _validate_spectral_inputs(
        values,
        time_increment=time_increment,
        component_names=component_names,
        analysis_name="PSD",
    )

    if nperseg is None:
        segment_length = min(len(signal_values), 256)
    else:
        if (
            isinstance(nperseg, bool)
            or not isinstance(nperseg, (int, np.integer))
            or nperseg < 2
        ):
            raise ValueError("Welch segment length must be an integer of at least two.")
        segment_length = min(len(signal_values), int(nperseg))

    frequencies, psd = welch(
        signal_values,
        fs=1.0 / time_increment,
        nperseg=segment_length,
        axis=0,
    )

    columns = {"Frequency (Hz)": frequencies}
    for index, component_name in enumerate(component_names):
        columns[f"{component_name} PSD"] = psd[:, index]
    return pd.DataFrame(columns)


def create_power_spectrum_data(
    values: np.ndarray,
    *,
    time_increment: float,
    component_names: Sequence[object],
    max_samples: int | None = None,
) -> pd.DataFrame:
    """Return one-sided power spectrum as squared FFT magnitudes."""
    signal_values, time_increment = _validate_spectral_inputs(
        values,
        time_increment=time_increment,
        component_names=component_names,
        analysis_name="power spectrum",
    )
    fourier_data = create_fourier_data(
        signal_values,
        time_increment=time_increment,
        component_names=component_names,
        max_samples=max_samples,
    )

    columns = {"Frequency (Hz)": fourier_data["Frequency (Hz)"].to_numpy()}
    for index, component_name in enumerate(component_names):
        columns[f"{component_name} Power Spectrum"] = (
            fourier_data.iloc[:, index + 1].to_numpy() ** 2
        )
    return pd.DataFrame(columns)
