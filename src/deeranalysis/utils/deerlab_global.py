

import deerlab as dl
import pyepr as pyepr
import xarray as xr
import inspect
import numpy as np
import re

from deeranalysis.utils.deerlab_normal import apply_model_overrides, compactness_penalty
from deeranalysis.utils.deerlab_options import add_linked_amplitudes, dataset_pathways, distance_axis, experiment_info, get_experiment_option, link_pathways, model_params_to_dict


def _mod_depth_links(global_model):
    """
    Links for a shared modulation depth. Datasets fitted with a single pathway have a 'mod' parameter and the
    others one 'lam' per pathway, so only parameters which are present in several datasets are linked.
    """
    links = {}
    for param in global_model.signature:
        if match := re.fullmatch(r'(mod|lam\d+)_\d+', param):
            links.setdefault(match.group(1), []).append(param)
    return {name: params for name, params in links.items() if len(params) > 1}


def create_Vmodel(dataset,t,r,Pmodel=None,Bmodel=dl.bg_hom3d, pathways=[1]):
    experiment = experiment_info(get_experiment_option(dataset), dataset, dataset_pathways(dataset, pathways))
    return link_pathways(dl.dipolarmodel(t, r, Pmodel, Bmodel=Bmodel, experiment=experiment), dataset)

def build_global_model_data(datasets,*, bgmodel,linked_params,pathways,existing_overrides=None):
    r = distance_axis(1.5, 6)
    Nsignals = len(datasets)
    Vmodels = [None]*Nsignals
    
    for n,ds in enumerate(datasets):
        Vmodels[n] = create_Vmodel(ds,ds.coords['t'].values , r,pathways=pathways)

    global_model = dl.merge(*Vmodels)
    
    # Link parameters across models
    links_args = {}
    if 'pr' in linked_params:    
        links_args[f"P"] = [f"P_{j+1}" for j in range(len(datasets))]

    if 'background' in linked_params:
        links_args[f"conc"] = [f"conc_{j+1}" for j in range(len(datasets))]

    if 'mod-depth' in linked_params:
        links_args.update(_mod_depth_links(global_model))

    global_model = dl.link(global_model, **links_args)

    return {
        'params': model_params_to_dict(global_model, existing_overrides),
        'exp_type': None,
        'bg_model': None,
        'p_model': None,
        'pathways': pathways,
    }

def deerlab_global_fitting(datasets,linked_params,bg_model=dl.bg_hom3d, verbosity=0,
                               r=None,pathways=None,model_overrides=None, compactness=False, **kwargs):
    
    """Parameters
    ----------
    datasets : list
        List of PyEPR datasets to fit simultaneously.

    model: str or dl.Model
        DeerLab model to use for fitting. Can be a string (e.g. 'dd_gauss') or a custom dl.Model object. Default is 'dd_gauss' (1 Gaussian distribution).

    n_pops: int
        Number of populations to fit. Default is 2.
    bg_model: str
        Background model to use. Default is 'bg_hom3d' (3D homogeneous distribution).

    verbosity: int
        Level of output during fitting. 0 for silent, 1 for basic info, 2 for detailed info. Default is 1.
    
    r: array-like
        Distance axis for the fit. If None, it will be automatically determined from the datasets.

    pathways: list of ints or list of list of ints
        List specifying which pathways to include in the fit. Can be a list of integers (e.g. [1,2]) to include the same pathways for all datasets, or a list of lists (e.g. [[1,2],[1,3]]) to specify different pathways for each dataset. If None, all pathways will be included.

    compactness: bool
        Whether to apply a compactness penalty to the distance distribution, which has to be linked. Default is False.

    **kwargs:
        Additional keyword arguments to pass to the DeerLab fit function (e.g. regparam, fit_range, etc.).
        """

    if isinstance(datasets,xr.DataArray):
        datasets = [datasets]
    elif not isinstance(datasets,list):
        raise ValueError("Datasets should be a list of xarray DataArrays or a single DataArray.")


    if not isinstance(bg_model, dl.Model) and isinstance(bg_model, str):
        if hasattr(dl, bg_model):
            bg_model = getattr(dl, bg_model)
        else:
            raise ValueError(f"Unsupported background model string: {bg_model}. Please choose a valid background model from DeerLab.")
    elif not isinstance(bg_model, dl.Model):
        raise ValueError("Background model should be a string or a dl.Model object.")
    

    if compactness and 'pr' not in linked_params:
        raise ValueError("Compactness needs a distance distribution that is shared by all datasets. Link P(r) or turn compactness off.")

    if pathways is None:
        pathways = [1,2,3,4,5]


    Vs = []
    ts = []
    for ds in datasets:
        Vexp = ds.values
        Vexp = dl.correctphase(Vexp)
        Vexp /= np.max(Vexp)
        Vs.append(Vexp)
        ts.append(ds.coords['t'].values)

    Nsignals = len(Vs)

    if r is None:
        r = distance_axis(1.5, 10, step=0.05)
    
    Vmodels = [None]*len(datasets)
    
    for n,ds in enumerate(datasets):
        Vmodels[n] = create_Vmodel(ds,ds.coords['t'].values , r,pathways=pathways)

    global_model = dl.merge(*Vmodels)

    # Link parameters across models
    links_args = {}
    if 'pr' in linked_params:    
        links_args[f"P"] = [f"P_{j+1}" for j in range(len(datasets))]

    if 'background' in linked_params:
        links_args[f"conc"] = [f"conc_{j+1}" for j in range(len(datasets))]

    if 'mod-depth' in linked_params:
        links_args.update(_mod_depth_links(global_model))

    global_model = dl.link(global_model, **links_args)
    if model_overrides:
        apply_model_overrides(global_model, model_overrides)


    if compactness:
        # DeerLab weights several datasets by their noise, so the penalty has to be scaled in the same way
        scale = np.linalg.norm([1/dl.der_snr(V) for V in Vs]) if Nsignals > 1 else 1
        kwargs['penalties'] = compactness_penalty(r, scale)

    fit = dl.fit(global_model, Vs,**kwargs)

    fit.Vmodel = global_model
    fit.r = r
    fit.bg_model = bg_model
    fit.Vexp = Vs
    fit.t = ts
    fit.pathways = [dataset_pathways(ds, pathways) for ds in datasets]
    for i, p_ways in enumerate(fit.pathways):
        add_linked_amplitudes(fit, p_ways, f'_{i+1}')
    fit.bg = background_func_global(ts,Vmodels,fit)
    fit.P, fit.PUncert = extract_global_P(fit)

    # Total modulation depth of each dataset, summed over its pathways. Linked parameters have no suffix.
    lam = []
    for i, p_ways in enumerate(fit.pathways):
        names = ['mod'] if len(p_ways) == 1 else [f'lam{p}' for p in p_ways]
        lam.append(sum(getattr(fit, f'{name}_{i+1}' if hasattr(fit, f'{name}_{i+1}') else name) for name in names))

    for i in range(len(fit.stats)):
        fit.stats[i]['SNR'] = 1/fit.noiselvl[i]
        fit.stats[i]['lam'] = lam[i]
        fit.stats[i]['MNR'] = fit.stats[i]['lam'] / fit.noiselvl[i]
    # fit.stats['SNR'] = 1/fit.noiselvl

    return fit

def extract_global_P(fit):
    n_datasets = len(fit.Vexp)
    if hasattr(fit, 'P'):
        Ps = [fit.P for i in range(n_datasets)]
        Puncerts = [fit.PUncert for i in range(n_datasets)]
        return Ps, Puncerts
    else:

        return [getattr(fit, f'P_{i+1}') for i in range(n_datasets)], [getattr(fit, f'P_{i+1}Uncert') for i in range(n_datasets)]
    
    
def background_func_global(ts,Vmodels,fit):
    """ 
    Computes the background function for each dataset. 

    Currently limited to normal paramterization. 
    

    Parameters
    ----------
    ts: list of arrays
        List of time axes for each dataset.
    Vmodels: list of dl.Models
        List of DeerLab models for each dataset, prior to merging.
    fit: dl.Fit
        The result of the global fit, containing the fitted parameters and the background model.
    Return:
    ------
    bg_funcs: list of arrays
        List of background functions for each dataset, evaluated at the time points of the datasets.

    """
    
    Bmodel = fit.bg_model
    physical_model = 'lam' in Bmodel.signature
    backgrounds = []
    P_scale = fit.P_scale if hasattr(fit, 'P_scale') else 1

    for i, (t, Vmodel) in enumerate(zip(ts, Vmodels)):
        suffix = f"_{i+1}"
        pathways = fit.pathways[i]

        Bmodel_params = {}

        for key in Bmodel.signature:
            if key in ['lam', 't']:
                continue # These parameters are handled separately below
            elif hasattr(fit, key): # The parameter is globalised so it has no suffix
                Bmodel_params[key] = getattr(fit, key)
            elif hasattr(fit, f"{key}{suffix}"): # The parameter is not globalised so we look for the suffixed version
                Bmodel_params[key] = getattr(fit, f"{key}{suffix}")
        prod = 1
        scale = 1

        if len(pathways) > 1:
            for idx, p_id in enumerate(pathways):
                if isinstance(p_id, list): # Adds support for linked pathways e.g. lam23 when lam 2 = lam3
                    if hasattr(fit,f"lam{p_id[0]}{p_id[1]}"):# The modulation depth is globalised so it has no suffix
                        lam = getattr(fit, f"lam{p_id[0]}{p_id[1]}")
                    else:
                        lam = getattr(fit, f"lam{p_id[0]}{p_id[1]}{suffix}")
                    scale += -1 * lam
                    for j in p_id:
                        reftime = getattr(fit, f"reftime{p_id}{suffix}")
                        if physical_model:
                            prod *= Bmodel(t=t - reftime, lam=lam, **Bmodel_params)
                        else:
                            prod *= Bmodel(t=t - reftime, **Bmodel_params)
                else:
                    reftime = getattr(fit, f"reftime{p_id}{suffix}")
                    if hasattr(fit, f"lam{p_id}{suffix}"):
                        lam = getattr(fit, f"lam{p_id}{suffix}")
                    else: # The modulation depth is globalised so it has no suffix
                        lam = getattr(fit, f"lam{p_id}")
                    if physical_model:
                        prod *= Bmodel(t=t - reftime, lam=lam, **Bmodel_params)
                    else:
                        prod *= Bmodel(t=t - reftime, **Bmodel_params)
                    scale += -1 * lam
        else:
            reftime = getattr(fit, f"reftime{suffix}")
            if hasattr(fit, 'mod'): # If the modulation depth is globalised, it has no suffix
                lam = getattr(fit, f"mod")
            else:
                lam = getattr(fit, f"mod{suffix}")
            if physical_model:
                prod *= Bmodel(t=t-reftime, lam = lam,**Bmodel_params)
            else:
                prod *= Bmodel(t=t-reftime, **Bmodel_params)
            scale += -1 * lam
        backgrounds.append(scale * prod*P_scale)

    return backgrounds