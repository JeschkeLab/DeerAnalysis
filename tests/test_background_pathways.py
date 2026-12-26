"""Background-only fits decay from the refocusing times of the experiment's pathways."""
import deerlab as dl
import numpy as np
import pytest
import xarray as xr

from deeranalysis.utils.deerlab_fitwarnings import check_fit_results
from deeranalysis.utils.deerlab_normal import deerlab_background_only
from deeranalysis.utils.deerlab_options import background_models, build_model_data, experiment_type_options, fit_to_dict

# Delays (ns), and the amplitude and refocusing time (us) of each pathway
SIMULATED = {
    "single": ([], {1: (0.3, 0)}),
    "4pDEER": ([400, 5200], {1: (0.3, 0.4)}),
    "5pDEER": ([2700, 2900, 300], {1: (0.3, 0.3), 5: (0.1, 2.7)}),
}


def make_dataset(exp, delays, pathways, bg_model=lambda t, lam: dl.bg_hom3d(t, 150, lam)):
    t = np.linspace(0.1, 5, 150)
    V = np.prod([bg_model(t - tref, lam) for lam, tref in pathways.values()], axis=0) + dl.whitegaussnoise(t, 0.005, seed=1)
    return xr.DataArray(V, dims="t", coords={"t": t},
                        attrs={"seq_name": exp, **{f"tau{i+1}": tau for i, tau in enumerate(delays)}})


@pytest.mark.parametrize("exp", SIMULATED)
def test_background_only_fit(exp):
    delays, pathways = SIMULATED[exp]
    fit = deerlab_background_only(make_dataset(exp, delays, pathways))  # default pathways
    assert fit.stats["chi2red"] < 1.5
    for p, (_, tref) in pathways.items():
        assert getattr(fit, "reftime" if len(pathways) == 1 else f"reftime{p}") == pytest.approx(tref, abs=0.05)
    assert fit_to_dict(fit, background_only=True)["pathways"] == list(pathways)
    assert not dl.bg_hom3d.conc.frozen and dl.bg_hom3d.conc.par0 == 50  # DeerLab's own model is not changed


@pytest.mark.parametrize("bg_model", [m["value"] for m in background_models if m["value"] != "none"])
@pytest.mark.parametrize("option", experiment_type_options, ids=lambda o: o["value"])
def test_model_for_every_experiment_and_background(option, bg_model):
    n = option["max_pathways"]
    dataset = make_dataset(option["value"], [400, 2600, 300], SIMULATED["single"][1])
    params = build_model_data(dataset, bg_model, [1, 2, 3, 4, 5], None)["params"]
    assert set(params) >= ({"mod", "reftime"} if n == 1 else {f"{name}{p}" for name in ("lam", "reftime") for p in range(1, n + 1)})


def test_warnings_with_frozen_parameters():
    dataset = make_dataset("4pDEER", *SIMULATED["4pDEER"], bg_model=lambda t, lam: dl.bg_strexp(t, 0.05, 1))
    fit = deerlab_background_only(dataset, bg_model=dl.bg_strexp)  # the modulation depth is frozen
    assert not any("'mod'" in w.message for w in check_fit_results(fit, fit.Vmodel))
