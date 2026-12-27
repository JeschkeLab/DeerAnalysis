"""Global and population fits of simulated 4-pulse, 5-pulse and DQC data, alone and together."""
import deerlab as dl
import numpy as np
import pytest
import xarray as xr

from deeranalysis.utils.deerlab_global import (
    build_global_model_data, create_Vmodel, deerlab_global_fitting,
)
from deeranalysis.utils.deerlab_options import dataset_pathways, experiment_type_options, plotly_deerlab
from deeranalysis.utils.deerlab_population import deerlab_population_fitting
from deeranalysis.utils.job_dispatch import _all_pathways

R = np.linspace(2, 6, 50)
# Time axis, delays (us) and amplitude of each pathway
SIMULATED = {
    "4pDEER": ((0.1, 2.5), [0.4, 2.6], {1: 0.3}),
    "5pDEER": ((0.1, 2.5), [2.6, 2.8, 0.3], {1: 0.3, 5: 0.1}),
    "DQC": ((-1, 1), [1.5, 1.5, 0.2], {1: 0.3}),
}
MIXES = [("4pDEER", "5pDEER"), ("5pDEER", "4pDEER"), ("5pDEER", "5pDEER"), ("DQC", "DQC"), ("DQC", "4pDEER")]


def make_dataset(exp):
    (tmin, tmax), delays, amps = SIMULATED[exp]
    t = np.linspace(tmin, tmax, 80)
    model = next(o["model"] for o in experiment_type_options if o["value"] == exp)
    reftimes = getattr(dl, model)(*delays, pathways=list(amps)).reftimes(*delays)
    pathways = [{"amp": 1 - sum(amps.values())}] + [{"amp": a, "reftime": tref} for a, tref in zip(amps.values(), reftimes)]
    K = dl.dipolarkernel(t, R, pathways=pathways, bg=lambda t, lam: dl.bg_hom3d(t, 50, lam))
    V = K @ dl.dd_gauss(R, 3.5, 0.3) + dl.whitegaussnoise(t, 0.005, seed=1)
    V = V + 1e-4j * np.random.default_rng(0).normal(size=len(t))
    return xr.DataArray(V, dims="t", coords={"t": t},
                        attrs={"exp_type": exp, **{f"tau{i+1}": 1e3 * tau for i, tau in enumerate(delays)}})


def check_fit(fit, exps):
    # Only the simulated pathways are selected, except that 5 does not exist for 4-pulse DEER and DQC
    assert fit.pathways == [list(SIMULATED[exp][2]) for exp in exps]
    assert _all_pathways(fit) == ([1, 5] if "5pDEER" in exps else [1])
    for i, exp in enumerate(exps):
        assert np.all(np.isfinite(fit.bg[i]))
        assert fit.stats[i]["lam"] == pytest.approx(sum(SIMULATED[exp][2].values()), abs=0.1)


@pytest.mark.parametrize("exps", MIXES)
def test_global(exps):
    fit = deerlab_global_fitting([make_dataset(e) for e in exps], linked_params=["pr"], pathways=[1, 5], r=R)
    check_fit(fit, exps)
    for i in range(len(exps)):
        plotly_deerlab(fit, showPathways=True, index=i)


@pytest.mark.parametrize("exps", MIXES + [("4pDEER", "4pDEER", "5pDEER")])
def test_global_linked_modulation_depth(exps):
    datasets = [make_dataset(e) for e in exps]
    options = dict(linked_params=["pr", "background", "mod-depth"], pathways=[1, 5])
    check_fit(deerlab_global_fitting(datasets, r=R, **options), exps)
    params = build_global_model_data(datasets, bgmodel="bg_hom3d", **options)["params"]
    n_5pulse = exps.count("5pDEER")
    assert ("lam5" in params) == (n_5pulse > 1)
    assert ("mod" in params) == (len(exps) - n_5pulse > 1)


def test_global_compactness():
    datasets = [make_dataset("4pDEER"), make_dataset("DQC")]
    r = np.linspace(2, 8, 60)
    fit = deerlab_global_fitting(datasets, ["pr"], pathways=[1], r=r, compactness=True)
    assert dl.diststats(r, fit.P[0])[0]["std"] == pytest.approx(0.3, abs=0.05)
    with pytest.raises(ValueError, match="Compactness"):
        deerlab_global_fitting(datasets, [], pathways=[1], r=r, compactness=True)


@pytest.mark.parametrize("exps", MIXES)
def test_population(exps):
    check_fit(deerlab_population_fitting([make_dataset(e) for e in exps], n_pops=2, pathways=[1, 5], r=R), exps)


@pytest.mark.parametrize("fitting", [
    lambda datasets: deerlab_global_fitting(datasets, linked_params=["pr"], pathways=[1, 2, 3], r=R),
    lambda datasets: deerlab_population_fitting(datasets, n_pops=2, pathways=[1, 2, 3], r=R),
])
def test_dqc_with_several_pathways(fitting):
    fit = fitting([make_dataset("DQC"), make_dataset("4pDEER")])
    assert fit.pathways == [[1, 2, 3]] * 2
    assert all(np.all(np.isfinite(bg)) for bg in fit.bg)


def test_no_pathway_left_for_a_dataset():
    with pytest.raises(ValueError, match="4-pulse DEER"):
        dataset_pathways(make_dataset("4pDEER"), [5])


@pytest.mark.parametrize("option", experiment_type_options, ids=lambda o: o["value"])
def test_model_for_every_experiment(option):
    t = np.linspace(0.1, 2, 20)
    dataset = xr.DataArray(t, dims="t", attrs={"exp_type": option["value"], "tau1": 400, "tau2": 2600, "tau3": 300})
    model = create_Vmodel(dataset, t, R, pathways=[1])
    assert {"mod", "reftime"} <= set(model.signature)
