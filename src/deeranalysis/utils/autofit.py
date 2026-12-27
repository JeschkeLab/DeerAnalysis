"""Fits a dataset with many models in parallel and keeps the ones which describe it well."""
import os
from itertools import chain, combinations

import deerlab as dl
import multiprocess
import numpy as np
from threadpoolctl import threadpool_limits

from deeranalysis.utils.database import DEFAULT_MAX_WORKERS
from deeranalysis.utils.deerlab_fitwarnings import CRITICAL, check_fit_results
from deeranalysis.utils.deerlab_normal import deerlab_fitting, fit_summary
from deeranalysis.utils.deerlab_options import distance_axis, get_experiment_option
from deeranalysis.utils.deernet import deernet2

AUTOFIT_MODELS = {
    None: "Non-parametric",
    "dd_gauss": "1 Gaussian",
    "dd_gauss2": "2 Gaussians",
    "dd_gauss3": "3 Gaussians",
    "deernet": "DeerNet",
}
#: Groups of models whose progress is counted together. Each is part of the names of its models.
FIT_TYPES = ("Non-parametric", "Gaussian", "DeerNet")

#: Absolute limits of the distance axis in nm
R_MIN, R_MAX = 1.25, 12

#: Parameters which can be poorly determined without affecting the distance distribution
NUISANCE_PARAMETERS = ("conc", "reftime")


def autofit_candidates(dataset, deernet=False):
    """
    Every combination of distance model and pathways to try for a dataset.

    All sets of pathways contain pathway 1, as a set can fail because of a single pathway that is not in the data.
    Equally likely pathways, such as 2 and 3 of 4-pulse DEER, are only tried together.
    DeerNet only models pathway 1, and is only tried if `deernet` is True and it supports the experiment.

    Returns
    -------
    list of (str or None, list of int)
        The key of the model in `AUTOFIT_MODELS` and the pathways.
    """
    option = get_experiment_option(dataset)
    linked = option.get("link", [])
    others = [linked] * bool(linked) + [[p] for p in range(2, option["max_pathways"] + 1) if p not in linked]
    pathway_sets = [sorted([1, *chain(*extra)]) for n in range(len(others) + 1) for extra in combinations(others, n)]
    candidates = [(model, pathways) for pathways in pathway_sets for model in AUTOFIT_MODELS if model != "deernet"]
    return candidates + [("deernet", [1])] * (deernet and "deernet" in option)


def distance_limits(t):
    """
    Shortest and longest distance in nm that a trace with the time axis `t` (in µs) can resolve.

    The shortest is the one whose highest dipolar frequency (twice 52.04 MHz/r³) is still sampled at the shortest time
    step, rounded to the nearest 0.25 nm. The longest is the longest mean distance the trace length can
    resolve, rounded up to 0.5 nm: beyond it, P(r) can't be told from the background.
    """
    r_min = max(np.round(4 * np.cbrt(4 * 52.04 * np.diff(t).min())) / 4, R_MIN)
    r_max = min(np.ceil(10 * np.cbrt(t.max() / 2)) / 2, R_MAX)
    return r_min, r_max


def deernet_fitting(dataset, mask, model_dir):
    """Fit with DeerNet, and check that its networks agree."""
    fit = deernet2(dataset, 512, model_dir=model_dir, mask=mask)
    if np.isnan(fit.stats["lam"]):
        raise ValueError("DeerNet's networks do not agree on the background, or found no modulation.")
    return fit


def run_candidate(args):
    """
    Fit one candidate.

    Parameters
    ----------
    args : (xr.DataArray, np.ndarray or None, str or None, dict, str or None, list of int)
        The dataset, its mask, the folder of the DeerNet models, the options of `distance_axis`, and a candidate from `autofit_candidates`.

    Returns
    -------
    dict
        The name of the fit, with either its results or the `reason` it was excluded.
    """
    dataset, mask, deernet_dir, axis, model, pathways = args
    name = f"{AUTOFIT_MODELS[model]} [{','.join(map(str, pathways))}]"
    dataset = dataset.copy(deep=True)
    try:
        if model == "deernet":
            fit = deernet_fitting(dataset, mask, deernet_dir)
        else:
            fit = deerlab_fitting(dataset, compactness=False, model=model and getattr(dl, model), pathways=pathways,
                                  mask=mask, link_pathways=True, r=distance_axis(*distance_limits(dataset.t.values), **axis))
    except Exception as error:
        return {"name": name, "reason": f"The fit failed: {error}"}

    critical = [w for w in check_fit_results(fit, getattr(fit, "Vmodel", None)) if w.level == CRITICAL
                and not getattr(w, "parameter_name", "").startswith(NUISANCE_PARAMETERS)]
    if critical:
        reasons = dict.fromkeys(f"{w.title}: {w.parameter_name}" if hasattr(w, "parameter_name") else w.title
                                for w in critical)
        return {"name": name, "reason": "; ".join(reasons)}
    return {"name": name, **fit_summary(fit)}


def select_fits(results):
    """
    Split the results of `run_candidate` into acceptable and excluded fits.

    Fits are also excluded if their reduced chi-squared is higher than that of the best fit by more than twice
    its expected statistical spread. Being relative, this does not depend on the estimate of the noise level.
    DeerNet has no BIC and ignores the data before the zero time, so it is not used as the best fit if there are others.

    Returns
    -------
    dict
        The acceptable `fits`, best (lowest BIC) first and DeerNet last, and the `excluded` ones with their `reason`.
    """
    fits = [r for r in results if "reason" not in r]
    excluded = [r for r in results if "reason" in r]
    if fits:
        reference = [fit for fit in fits if "bic" in fit["gof"]] or fits
        best = min(fit["gof"]["chi2red"] for fit in reference)
        limit = best * (1 + 2 * np.sqrt(2 / len(reference[0]["t"])))
        excluded += [{"name": fit["name"], "reason": f"Describes the data worse than the best fit "
                      f"(χ² of {fit['gof']['chi2red']:.2f} instead of {best:.2f})"}
                     for fit in fits if fit["gof"]["chi2red"] > limit]
        fits = sorted((fit for fit in fits if fit["gof"]["chi2red"] <= limit), key=lambda fit: fit["gof"].get("bic", np.inf))
    return {"fits": fits, "excluded": sorted(excluded, key=lambda fit: fit["name"])}


def count_fits(results, candidates):
    """
    Count the acceptable and rejected fits of each fit type so far.

    Until all fits are done the counts are provisional, as a better fit can still cause others to be rejected.

    Parameters
    ----------
    results : list of dict
        The results of `run_candidate` so far.
    candidates : list
        All candidates, from `autofit_candidates`.

    Returns
    -------
    list of dict
        The `name` of each fit type, with its number of `acceptable` and `rejected` fits and the `total` to run.
    """
    selected = select_fits(results)

    def count(names, fit_type):
        return sum(fit_type in name for name in names)
    counts = [{"name": fit_type,
               "acceptable": count((fit["name"] for fit in selected["fits"]), fit_type),
               "rejected": count((fit["name"] for fit in selected["excluded"]), fit_type),
               "total": count((AUTOFIT_MODELS[model] for model, _ in candidates), fit_type)} for fit_type in FIT_TYPES]
    return [c for c in counts if c["total"]]


def autofit(dataset, mask=None, workers=None, progress=None, deernet_dir=None, axis=None):
    """
    Fit a dataset with every candidate in parallel, and select the acceptable fits.

    Parameters
    ----------
    dataset : xr.DataArray
    mask : np.ndarray, optional
    workers : int, optional
        Number of processes. By default half of the CPU cores.
    progress : callable, optional
        Called with the counts from `count_fits` at the start and after each fit.
    deernet_dir : str, optional
        Folder with the DeerNet models. If it does not exist, DeerNet is not tried.
    axis : dict, optional
        Options of `distance_axis`.

    Returns
    -------
    dict
        See `select_fits`.
    """
    candidates = autofit_candidates(dataset, deernet=os.path.isdir(deernet_dir or ""))
    jobs = [(dataset, mask, deernet_dir, axis or {}, *candidate) for candidate in candidates]
    workers = min(workers or DEFAULT_MAX_WORKERS, len(jobs))
    results = []

    def collect(finished):
        if progress:
            progress(count_fits(results, candidates))
        for result in finished:
            results.append(result)
            if progress:
                progress(count_fits(results, candidates))
        return select_fits(results)

    if workers == 1:
        return collect(map(run_candidate, jobs))
    # One thread per process, so that they don't compete for the same cores
    with multiprocess.get_context("spawn").Pool(workers, threadpool_limits, (1,)) as pool:
        return collect(pool.imap_unordered(run_candidate, jobs))
