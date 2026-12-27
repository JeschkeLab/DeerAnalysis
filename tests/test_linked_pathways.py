"""Pathways 2 and 3 have the same amplitude by default, if they are equally likely in the experiment."""
import deerlab as dl
import numpy as np
import pytest
import xarray as xr

from deeranalysis.utils import database as db
from deeranalysis.utils.autofit import run_candidate
from deeranalysis.utils.deerlab_global import deerlab_global_fitting
from deeranalysis.utils.deerlab_normal import deerlab_fitting
from deeranalysis.utils.deerlab_options import build_model_data, plotly_deerlab
from deeranalysis.utils.deerlab_population import deerlab_population_fitting

R = np.linspace(2, 6, 50)


def make_dataset(exp="4pDEER"):
    """4-pulse DEER data with amplitudes of 0.3 for pathway 1, and 0.05 for pathways 2 and 3."""
    t = np.linspace(0.1, 3.3, 150)
    pathways = [{"amp": 0.6}, {"amp": 0.3, "reftime": 0.4}, {"amp": 0.05, "reftime": 3.4}, {"amp": 0.05, "reftime": 0}]
    V = dl.dipolarkernel(t, R, pathways=pathways, bg=lambda t, lam: dl.bg_hom3d(t, 50, lam)) @ dl.dd_gauss(R, 3.5, 0.3)
    V = V + dl.whitegaussnoise(t, 0.003, seed=1) + 1e-4j * np.random.default_rng(0).normal(size=len(t))
    return xr.DataArray(V, dims="t", coords={"t": t},
                        attrs={"exp_type": exp, "tau1": 400, "tau2": 3000, "tau3": 300})


@pytest.mark.parametrize("exp, linked", [("4pDEER", True), ("5pDEER", True), ("RIDME", True), ("DQC", True), ("SIFTER", False)])
def test_linked_experiments(exp, linked):
    def params(pathways):
        return build_model_data(make_dataset(exp), "bg_hom3d", pathways, [2, 6])["params"]

    assert ("lam23" in params([1, 2, 3])) == linked
    assert ("lam2" in params([1, 2, 3])) != linked
    assert "lam2" in params([1, 2]) and "lam3" in params([1, 3])


def test_setting(tmp_path):
    db.init_db(tmp_path)
    try:
        db.save_fit_settings(db.DEFAULT_DISTANCE_AXES, link_pathways=False)
        params = build_model_data(make_dataset(), "bg_hom3d", [1, 2, 3], [2, 6])["params"]
        assert "lam2" in params and "lam3" in params and "lam23" not in params
        fit = run_candidate((make_dataset(), None, None, {"step": 0.1}, None, [1, 2, 3]))  # AutoFit always links them
        assert "lam23" in fit["model_description"]
    finally:
        db.engine = db.Session = None


def test_single_fit():
    fit = deerlab_fitting(make_dataset(), compactness=False, pathways=[1, 2, 3], r=R)
    assert fit.lam2 == fit.lam3 == fit.lam23 == pytest.approx(0.05, abs=0.02)
    assert fit.stats["lam"] == pytest.approx(0.4, abs=0.03)
    plotly_deerlab(dl.json_loads(dl.json_dumps(fit)), showPathways=True)


@pytest.mark.parametrize("fitting", [
    lambda datasets: deerlab_global_fitting(datasets, linked_params=["pr"], pathways=[1, 2, 3], r=R),
    lambda datasets: deerlab_global_fitting(datasets, linked_params=["pr", "mod-depth"], pathways=[1, 2, 3], r=R),
    lambda datasets: deerlab_population_fitting(datasets, n_pops=2, pathways=[1, 2, 3], r=R),
])
def test_several_datasets(fitting):
    fit = fitting([make_dataset(), make_dataset()])
    for i, stats in enumerate(fit.stats):
        assert getattr(fit, f"lam2_{i+1}") == getattr(fit, f"lam3_{i+1}")
        assert stats["lam"] == pytest.approx(0.4, abs=0.04)
        assert 0.5 < np.max(fit.bg[i]) < 0.75


def test_linked_modulation_depth_of_different_experiments():
    """Pathway 2 of 3-pulse DEER is not linked to pathway 3, and not mixed up with that of 4-pulse DEER."""
    fit = deerlab_global_fitting([make_dataset(exp) for exp in ("3pDEER", "3pDEER", "4pDEER", "4pDEER")],
                                 linked_params=["pr", "mod-depth"], pathways=[1, 2, 3], r=R)
    assert fit.stats[0]["lam"] == pytest.approx(fit.lam1 + fit.lam2)
    assert fit.stats[2]["lam"] == pytest.approx(fit.lam1 + 2 * fit.lam23)
