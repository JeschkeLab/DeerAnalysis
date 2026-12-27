"""Checks which models AutoFit tries, which it keeps, and that its results can be shown and saved."""
from datetime import datetime, timezone
from types import SimpleNamespace

import deerlab as dl
import numpy as np
import pytest
import xarray as xr

from deeranalysis.components.autofit_results import excluded_table, results_rows, results_summary
from deeranalysis.components.fit_page_components import fit_tab_contents
from deeranalysis.utils import database as db
from deeranalysis.utils.autofit import (
    AUTOFIT_MODELS, autofit, autofit_candidates, count_fits, deernet_fitting, distance_limits, select_fits)
from deeranalysis.utils.deerlab_normal import deerlab_background_only, deerlab_fitting
from deeranalysis.utils.job_dispatch import run_autofit_job, save_fit_from_job
from deeranalysis.utils.job_tracking import to_jsonable

R = np.linspace(1.5, 6, 100)


def make_dataset(P):
    """4-pulse DEER data with only pathway 1."""
    t = np.linspace(0.1, 3.2, 150)
    V = dl.dipolarkernel(t - 0.4, R, mod=0.3, bg=lambda t, lam: dl.bg_hom3d(t, 60, lam)) @ P
    return xr.DataArray(V + dl.whitegaussnoise(t, 0.005, seed=1), dims="t", coords={"t": t},
                        attrs={"exp_type": "4pDEER", "tau1": 400, "tau2": 3000})


@pytest.fixture(scope="module")
def bimodal():
    return autofit(make_dataset(dl.dd_gauss2(R, 2.8, 0.15, 4.0, 0.2, 0.5, 0.5)))


@pytest.mark.parametrize("exp, n_sets", [("single", 1), ("3pDEER", 2), ("4pDEER", 4), ("5pDEER", 8), ("RIDME", 4), ("SIFTER", 4), ("DQC", 2)])
def test_candidates(exp, n_sets):
    dataset = SimpleNamespace(attrs={"exp_type": exp})
    candidates = autofit_candidates(dataset)
    assert len(candidates) == n_sets * (len(AUTOFIT_MODELS) - 1)
    supported = exp in ("single", "4pDEER", "RIDME")
    assert autofit_candidates(dataset, deernet=True) == candidates + [("deernet", [1])] * supported
    assert all(pathways[0] == 1 for _, pathways in candidates)
    if exp not in ("3pDEER", "SIFTER"):
        assert all((2 in pathways) == (3 in pathways) for _, pathways in candidates)


@pytest.mark.parametrize("seed", range(3))
def test_small_population(seed):
    """A 10% population is found, and the background is not fitted as long distances."""
    t = np.linspace(0, 4.7, 300)
    r = np.linspace(1.5, 8, 300)
    V = dl.dipolarkernel(t - 0.2, r, mod=0.5, bg=lambda t, lam: dl.bg_hom3d(t, 50, lam)) @ dl.dd_gauss2(
        r, 3.6, 0.2, 4.65, 0.2, 0.9, 0.1)
    dataset = xr.DataArray(V + dl.whitegaussnoise(t, 0.003, seed=seed), dims="t", coords={"t": t},
                           attrs={"exp_type": "single"})
    results = autofit(dataset)
    fits = {fit["name"]: fit for fit in results["fits"]}
    assert {"2 Gaussians [1]", "Non-parametric [1]"} <= set(fits), results["excluded"]
    for fit in fits.values():
        assert fit["gof"]["lam"] == pytest.approx(0.5, abs=0.03)
        assert fit["dist_stats"]["mean"]["value"] == pytest.approx(3.705, abs=0.05)


def test_bimodal_data(bimodal):
    names = [fit["name"] for fit in bimodal["fits"]]
    reasons = {e["name"]: e["reason"] for e in bimodal["excluded"]}
    assert names[0] == "2 Gaussians [1]"
    assert "Non-parametric [1]" in names
    assert "1 Gaussian [1]" in reasons
    assert "lam2" in reasons["2 Gaussians [1,2,3]"]
    assert len(names) + len(reasons) == 16


def test_select_fits():
    def fit(name, chi2, bic):
        return {"name": name, "t": [0] * 200, "gof": {"chi2red": chi2, "bic": bic}}
    # With 200 points, a chi-squared of up to 1.2 times the best is accepted
    results = select_fits([fit("a", 2.0, 5), fit("b", 2.3, 3), fit("c", 2.5, 1), {"name": "d", "reason": "failed"}])
    assert [f["name"] for f in results["fits"]] == ["b", "a"]
    assert [e["name"] for e in results["excluded"]] == ["c", "d"]
    assert select_fits([{"name": "d", "reason": "failed"}])["fits"] == []


def test_select_fits_with_deernet():
    """DeerNet is held to the same limit, but does not set it and is listed last."""
    def fit(name, **gof):
        return {"name": name, "t": [0] * 200, "gof": gof}
    deerlab = fit("a", chi2red=1.0, bic=5)
    assert select_fits([fit("DeerNet [1]", chi2red=0.5), deerlab])["fits"] == [deerlab, fit("DeerNet [1]", chi2red=0.5)]
    assert select_fits([fit("DeerNet [1]", chi2red=1.5), deerlab])["fits"] == [deerlab]


def test_deernet_without_modulation_depth(monkeypatch):
    monkeypatch.setattr("deeranalysis.utils.autofit.deernet2", lambda *args, **kwargs: dl.FitResult(stats={"lam": np.nan}))
    with pytest.raises(ValueError, match="do not agree"):
        deernet_fitting(None, None, "")


def test_count_fits():
    def fit(name, chi2):
        return {"name": name, "t": [0] * 200, "gof": {"chi2red": chi2, "bic": 0}}
    results = [fit("Non-parametric [1]", 1.0), fit("1 Gaussian [1]", 2.0), fit("2 Gaussians [1]", 1.1)]
    candidates = [(model, [1]) for model in AUTOFIT_MODELS if model != "deernet"]
    assert count_fits(results, candidates) == [
        {"name": "Non-parametric", "acceptable": 1, "rejected": 0, "total": 1},
        {"name": "Gaussian", "acceptable": 1, "rejected": 1, "total": 3}]


def test_failed_fits_are_excluded():
    dataset = make_dataset(dl.dd_gauss(R, 3, 0.2))
    del dataset.attrs["tau2"]
    progress = []
    results = autofit(dataset, workers=1, progress=lambda *args: progress.append(args))
    assert [[counts["rejected"] for counts in args[0]] for args in progress[::16]] == [[0, 0], [4, 12]]
    assert len(progress) == 17
    assert results["fits"] == [] and all("failed" in e["reason"] for e in results["excluded"])


def test_tables(bimodal):
    results = to_jsonable(bimodal)
    rows = results_rows(results["fits"])
    assert (rows[0]["id"], rows[0]["name"]) == ("0", "2 Gaussians [1]")
    assert rows[0]["mean"] == pytest.approx(3.4, abs=0.1) and set(rows[0]["warnings"]) == {"critical", "moderate"}
    assert "1 Gaussian [1]" in str(excluded_table(results["excluded"]))
    assert "None of the models" in str(results_summary([], "data"))
    fits = [{"name": name, "dist_stats": {"mean": {"value": mean}}} for name, mean in [("a", 3.5), ("b", 3.421)]]
    assert "2 acceptable fits, mean distance 3.42–3.50 nm. Best: a." in str(results_summary(fits, "data"))
    assert "1 acceptable fit, mean distance 3.50 nm. Best: a." in str(results_summary(fits[:1], "data"))


def test_expanded_fit(bimodal):
    """The window of a fit can be filled from the stored results, for each type of fit."""
    fits = {fit["name"]: fit for fit in to_jsonable(bimodal)["fits"]}
    for name, has_lcurve in (("Non-parametric [1]", True), ("2 Gaussians [1]", False)):
        gof, lcurve, dist_stats, spectrum = fit_tab_contents(fits[name])
        assert gof.data and spectrum.data
        assert bool(lcurve.data) == has_lcurve
        assert "mean" in [row[0] for row in dist_stats["body"]]


def test_job_and_save(tmp_path, monkeypatch, bimodal):
    monkeypatch.setattr("deeranalysis.utils.job_dispatch.autofit", lambda *args, **kwargs: bimodal)
    db.init_db(str(tmp_path))
    session = db.get_session()
    session.add(db.Dataset(name="d", project="p", sample="s", t=[0.0, 1.0], V=[1.0, 0.5], V_im=[0.0, 0.0],
                           exp="4pDEER", delays={"tau1": 400, "tau2": 3000}))
    session.commit()
    params = {"dataset_id": 1, "fit_name": "AutoFit"}
    for _ in range(2):
        job = SimpleNamespace(job_type="auto_fit", params=params, created_at=datetime.now(timezone.utc))
        save_fit_from_job(job, run_autofit_job(params))
        save_fit_from_job(job, bimodal)  # already saved from this job
    names = [name for name, in session.query(db.Fit.name)]
    session.close()
    db.engine.dispose()
    db.engine = db.Session = None
    assert len(names) == len(set(names)) == 2 * len(bimodal["fits"])
    assert {"AutoFit - 2 Gaussians [1]", "AutoFit - 2 Gaussians [1]_1"} <= set(names)


@pytest.mark.parametrize("fit", [deerlab_fitting, deerlab_background_only])
def test_chi2_without_mask(fit):
    """Fits queued for a dataset without a mask are passed mask=None."""
    assert np.isfinite(fit(make_dataset(dl.dd_gauss(R, 3, 0.2)), mask=None, pathways=[1]).stats["chi2red"])


@pytest.mark.parametrize("dt, t_max, r_min, r_max", [
    (0.008, 5, 1.25, 7),  # the absolute minimum
    (0.016, 5, 1.5, 7),
    (0.032, 3, 2, 6),
])
def test_distance_limits(dt, t_max, r_min, r_max):
    """The limits of the distance axis follow from the shortest time step and the length of the trace."""
    assert distance_limits(np.r_[0, dt, np.linspace(3 * dt, t_max, 50)]) == (r_min, r_max)
