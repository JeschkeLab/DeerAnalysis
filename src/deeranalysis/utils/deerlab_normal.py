import numpy as np
from scipy.optimize import curve_fit
import deerlab as dl
import matplotlib.pyplot as plt
from deeranalysis.utils.deerlab_options import add_linked_amplitudes, background_only_model, distance_axis, dists_stats_to_list, experiment_info, fit_to_dict, get_experiment_option, link_pathways
from deeranalysis.utils.deerlab_fitwarnings import check_fit_results, warnings_to_dict
from scipy.integrate import cumulative_trapezoid
import logging
import importlib
import scipy.fft as fft
from deerlab import correctphase
from scipy.interpolate import interp1d
import re
import numbers
import scipy.signal as sig
from scipy.optimize import minimize,brute
import scipy.optimize as opt
import scipy.signal as signal

def apply_model_overrides(model, overrides):
    """Apply parameter overrides (par0/lb/ub/frozen) to a DeerLab model in-place."""
    for param_name, param_data in overrides.items():
        if not hasattr(model, param_name):
            continue
        param = getattr(model, param_name)
        if not hasattr(param, 'set'):
            continue
        lb, ub, par0 = (None if param_data.get(k) is None else float(param_data[k]) for k in ('lb', 'ub', 'par0'))
        if lb is not None and ub is not None:
            param.set(lb=lb, ub=ub)
        elif lb is not None:
            param.set(lb=lb)
        elif ub is not None:
            param.set(ub=ub)
        if par0 is not None:
            param.set(par0=par0)
        if param_data.get('frozen', False):
            param.freeze(par0 if par0 is not None else param.par0)
        else:
            param.unfreeze()

def MNR_estimate(Vexp, t, mask=None, norm=False):
    """
    Estimates the Modulation to Noise Ratio (MNR) of a DEER signal without fitting.
    This is done by applying a low pass filter to remove noise and then finding the peaks in the signal.

    Parameters
    ----------
    Vexp : np.ndarray
        The experimental DEER signal, real part only.
    t : np.ndarray
        The time axis of the DEER signal, in microseconds.
    mask : np.ndarray, optional
        The mask to apply to the data, by default None
    norm : bool, optional
        If True, the MNR will be normalised for sampling density, by default False
    
    Returns
    -------
    float
        The estimated MNR of the dataset.
    """
    if mask is not None:
        Vexp = Vexp[mask]
        t = t[mask]
    Vexp/=Vexp.max()

    
    # Vexp /= Vexp.max()
    SNR = 1/dl.noiselevel(Vexp)
    # Smoothing spline with a low-pass filter
    b,a = signal.butter(3,0.1) # 3rd order Butterworth low-pass filter with cutoff at 0.1 MHz
    Vexp_smooth = signal.filtfilt(b,a,Vexp)
    min_point = np.min(Vexp_smooth)
    N_points = len(Vexp_smooth)
    peaks = signal.find_peaks(
        Vexp_smooth, height=min_point,distance=N_points//4)
    
    est_lam = np.sum(peaks[1]['peak_heights']-min_point)
    MNR = est_lam*SNR
    return MNR

def val_in_us(Param):
    if len(Param.axis) == 0:
        if Param.unit == "us":
            return Param.value
        elif Param.unit == "ns":
            return Param.value / 1e3
    elif len(Param.axis) == 1:
        if Param.unit == "us":
            return Param.value + Param.axis[0]['axis']
        elif Param.unit == "ns":
            return (Param.value + Param.axis[0]['axis']) / 1e3 



def compactness_penalty(r, scale=1):
    """Penalty for the compactness of the distance distribution ``P``.

    Parameters
    ----------
    r : array_like
        Distance axis in nm.
    scale : float, optional
        Factor for the range of the penalty weight, to match the weight of the data in the fit (default: 1).
    """
    penalty = dl.dipolarpenalty(None, r, 'compactness', 'icc')
    penalty.weight.set(lb=5e-3 * scale, ub=2e-1 * scale)
    return penalty


def deerlab_fitting(dataset, compactness=True, model=None, exp_type='5pDEER', verbosity=0,
                 remove_crossing=True, bg_model=dl.bg_hom3d, **kwargs):
    """
    Analyze DEER data using DeerLab.
    This function performs a full analysis of a DEER dataset, including background correction,
    modulation depth estimation, and distance distribution fitting.
    Parameters
    ----------
    dataset : object
        A dataset object containing DEER experiment data, either as a complex signal,
        or a preprocessed real signal.
    compactness : bool, optional
        Whether to apply a compactness penalty during the fit (default: True).
        Only used when model=None (model-free analysis).
    model : callable, optional
        Model for the distance distribution P(r). If None, a model-free analysis is performed
        (default: None).
    ROI : bool, optional
        Whether to identify and return the region of interest (default: False).
    exp_type : str, optional
        Type of DEER experiment ('3pDEER', '4pDEER', or '5pDEER') (default: '5pDEER').
    verbosity : int, optional
        Level of verbosity for output information (default: 0).
    remove_crossing : bool, optional
        Whether to remove crossing echoes from the data. Only works with complex data 
        (default: True).
    bg_model : callable, optional
        Background model to use (default: dl.bg_hom3d).
    **kwargs : dict, optional
        Additional keyword arguments:
        - tau1, tau2, tau3 : float
            Tau values for the experiment in microseconds.
        - mask : array_like
            Mask for the experimental data.
        - pathways : list
            List of pathway contributions to include.
        - pulselength : float
            Length of the pulse in nanoseconds.
        - r : array_like
            Distance axis for the distribution.
        - regparam : str
            Method for regularization parameter selection ('bic' by default).
        - nnlsSolver : str
            Non-negative least squares solver ('qp' by default).
        - parametrization : str
            Method to parametrize the model ('reftimes' by default).
        - Vmodel : object
            Pre-constructed dipolar model.
        - bounds : dict
            Dictionary with bounds for model parameters.
    Returns
    -------
    fit : object
        Fit result object containing the fitted parameters, distance distribution,
        and other analysis results.
    rec_tau_max : float, optional
        Recommended maximum tau value. Only returned if ROI=True.
    Notes
    -----
    The function automatically extracts parameters from the dataset if available,
    otherwise it relies on the parameters passed via kwargs.
    """
                 
    Vexp:np.ndarray = dataset.data 

    if np.iscomplexobj(Vexp):
        Vexp,Vexp_im,_ = dl.correctphase(Vexp,full_output=True)
    elif remove_crossing:
        Warning("Crossing removal only works with complex data. Skipping")
        remove_crossing = False

    Vexp /= Vexp.max()

    # Extract params from dataset

    if 't' in dataset.coords: # If the dataset is a xarray and has sequence data
        t = dataset['t'].data
    else:
        raise ValueError("Time axis 't' not found in dataset coordinates. Please ensure the dataset has a time coordinate named 't'.")

    exp_opt = get_experiment_option(dataset, default=exp_type)
    exp_type = exp_opt['value']
    

    # Find mask if needed

    mask = kwargs.get("mask")
    noiselvl = dl.noiselevel(Vexp if mask is None else Vexp[mask])

    # Determine the pathways
    est_MNR = MNR_estimate(Vexp,t,mask=mask)

    if "pathways" in kwargs:
        pathways = kwargs.pop("pathways")
    else: 
        if exp_type == '4pDEER':
            if est_MNR < 40:
                pathways = [1]
            else:
                pathways = [1,2,3,4]
        elif exp_type == '5pDEER':
            if est_MNR < 40:
                pathways = [1,5]
            else:
                pathways = [1,2,3,4,5]

        elif exp_type == '3pDEER':
            pathways = [1,2]
        else:
            pathways = None

    if model is not None: # Compactness is only needed with model-free fitting
        compactness = False
    

    if verbosity > 1:
        print(f"Experiment type: {exp_type}, pathways: {pathways}")
        print("Experimental Parameters set to: " + " \t ".join(f"{d} {dataset.attrs[d]/1e3:.2f} us" for d in exp_opt['delays']))

    if "pulselength" in kwargs:
        pulselength = kwargs.pop("pulselength")/1e3
    elif hasattr(dataset,"sequence"):
        pulselength = tp/4
    elif hasattr(dataset,'attrs') and "pulse0_tp" in dataset.attrs:
        # seach over all pulses to find the longest pulse using regex
        pulselength = np.max([dataset.attrs[i] for i in dataset.attrs if re.match(r"pulse\d*_tp", i)])
        pulselength /= 1e3 # Convert to us
        pulselength /= 4 # The automated procedure does not require such broad allowances
    else:
        pulselength = 16/1e3
        
    experimentInfo = experiment_info(exp_opt, dataset, pathways, pulselength=pulselength)

    r = kwargs.pop('r', None)
    if r is None:
        r_max = np.ceil(np.cbrt(t.max()*6**3/2))
        r = distance_axis(1.5, r_max)

    # Default fit parameters
    defualt_fit_params = {'regparam':'bic','nnlsSolver':'qp'}
    for key in defualt_fit_params:
        if key not in kwargs:
            kwargs[key] = defualt_fit_params[key]

    # identify experiment
    if 'parametrization' in kwargs:
        parametrization = kwargs.pop('parametrization')
    else:
        parametrization = 'reftimes'

    
    if 'Vmodel' in kwargs:
        Vmodel = kwargs['Vmodel']
    else:
        Vmodel = dl.dipolarmodel(t, r, experiment=experimentInfo, Pmodel=model,Bmodel=bg_model,parametrization=parametrization)
        Vmodel = link_pathways(Vmodel, dataset, kwargs.pop('link_pathways', None))
        Vmodel.pathways = pathways
        Vmodel.experimentInfo = experimentInfo
        Vmodel.pulselength = pulselength

    if 'bounds' in kwargs:
        bounds = kwargs.pop('bounds')
        for key in bounds:
            if hasattr(Vmodel, key):
                getattr(Vmodel, key).set(lb=bounds[key][0], ub=bounds[key][1])

    if overrides := kwargs.pop('model_overrides', None):
        apply_model_overrides(Vmodel, overrides)

    # Cleanup extra args
    extra_args = ['tau1','tau2','tau3','exp_type','model','bg_model','compactness','ROI','verbosity','pulselength','Vmodel','parametrization']
    for arg in extra_args:
        if arg in kwargs:
            kwargs.pop(arg)

    # Core 
    if verbosity > 1:
        print('Starting Fitting')
    fit = dl.fit(Vmodel, Vexp, penalties=compactness_penalty(r) if compactness else None,
                 noiselvl=noiselvl,
                 verbose=verbosity,
                 **kwargs)
    if verbosity > 1:
        print('Fit complete')
    add_linked_amplitudes(fit, pathways or [])
    mod_labels = re.findall(r"(lam\d)'", str(fit.keys()))
    if mod_labels == []:
        mod_labels= ['mod']

    lam = 0
    for mod in mod_labels:
        lam += getattr(fit, mod)

    MNR = lam/fit.noiselvl
    fit.MNR = MNR
    fit.lam = lam


    fit.Vmodel = Vmodel
    fit.Bmodel = bg_model
    fit.Pmodel = model
    fit.dataset = dataset
    fit.r = r
    fit.Vexp = Vexp
    fit.t = t
    fit.mask = mask
    fit.pathways=pathways

    if bg_model is not None:
        fit.bg = background_func(t, fit)
    else:
        fit.bg = None
    fit.stats['MNR'] = MNR
    fit.stats['SNR'] = 1/fit.noiselvl
    fit.stats['lam'] = fit.lam

    if not hasattr(fit, "P"):
        fit.P = fit.evaluate(model,r)
        fit.PUncert = fit.propagate(model,r, lb=np.zeros_like(r))
    
    
    return fit

def fit_summary(fit):
    """Dictionary of a fit from `deerlab_fitting` or `deernet2` with its statistics and warnings, for storage in the database."""
    # DeerNet has no DeerLab model, so only its goodness of fit is checked
    warnings = check_fit_results(fit, getattr(fit, "Vmodel", None))
    return {**fit_to_dict(fit),
            "dist_stats": dists_stats_to_list(*dl.diststats(fit.r, fit.P, fit.PUncert)),
            "gof": fit.stats,
            "warnings": warnings_to_dict(warnings)}


def background_func(t, fit):
    Vmodel = fit.Vmodel
    Bmodel = fit.Bmodel
    pathways = Vmodel.pathways
    
    # Extract the parameters from the background model
    Bmodel_params = {}
    mod_depth=False
    for key in Bmodel.signature:
        if key == 'lam':
            mod_depth=True
            continue
        if key == 't':
            continue
        Bmodel_params[key] = getattr(fit, key)

    # get all reftimes
    if hasattr(fit, 'reftime') or hasattr(fit, 'reftime1'):
        if len(pathways) > 1:
            reftimes = []
            for i in pathways:
                if isinstance(i, list):
                    # linked pathway
                    for j in i:
                        reftimes.append(getattr(fit, f"reftime{pathways.index(j)+1}"))
                else:
                    reftimes.append(getattr(fit, f"reftime{i}"))
        else:
            reftimes = [getattr(fit, "reftime")]
    elif hasattr(fit, 'tau1'):
        expInfo = Vmodel.experimentInfo
        taus_names = expInfo.reftimes.__code__.co_varnames[:expInfo.reftimes.__code__.co_argcount]
        taus = {i:getattr(fit, i) for i in taus_names}
        reftimes = expInfo.reftimes(**taus)

    prod = 1
    scale = 1
    if len(pathways) > 1:
        for i,p_id in enumerate(pathways):
            if isinstance(p_id, list):
                # linked pathway
                lam = getattr(fit, f"lam{p_id[0]}{p_id[1]}")
                scale += -1 * lam
                for j in i:
                    reftime = getattr(fit, f"reftime{pathways.index(j)+1}")
                    if mod_depth:
                        prod *= Bmodel(t=t-reftime,lam=lam,**Bmodel_params)
                    else:
                        prod *= Bmodel(t=t-reftime, **Bmodel_params)

            else:
                reftime = reftimes[i]
                # reftime = getattr(fit, f"reftime{i}")
                lam = getattr(fit, f"lam{p_id}")
                if mod_depth:
                    prod *= Bmodel(t=t-reftime,lam=lam,**Bmodel_params)
                else:
                    prod *= Bmodel(t=t-reftime, **Bmodel_params)

                scale += -1 * lam
    else:
        # reftime = getattr(fit, f"reftime")
        reftime = reftimes[0]
        lam = getattr(fit, f"mod")
        if mod_depth:
            prod *= Bmodel(t=t-reftime,lam=lam,**Bmodel_params)
        else:
            prod *= Bmodel(t=t-reftime, **Bmodel_params)
        scale += -1 * lam
    
    if hasattr(fit,'P_scale'):
        scale *= fit.P_scale
    elif hasattr(fit,'scale'):
        scale *= fit.scale

    return scale * prod


def deerlab_background_only(dataset, bg_model=dl.bg_hom3d, pathways=None, verbosity=0, **kwargs):
    """
    Fit a signal without any intramolecular contribution, using the same pathways and refocusing times as a full fit.

    If pathways is None, pathway 1 and the recommended pathways of the experiment are used.
    """
    Vexp:np.ndarray = dataset.data 
    t = dataset['t'].data

    if np.iscomplexobj(Vexp):
        Vexp,Vexp_im,_ = dl.correctphase(Vexp,full_output=True)

    Vexp /= Vexp.max()

    
    mask = kwargs.get("mask")
    noiselvl = dl.noiselevel(Vexp if mask is None else Vexp[mask])
    
    # Default fit parameters
    defualt_fit_params = {'regparam':'bic','nnlsSolver':'qp'}
    for key in defualt_fit_params:
        if key not in kwargs:
            kwargs[key] = defualt_fit_params[key]

    Vmodel, pathways = background_only_model(dataset, bg_model, pathways)


    if 'bounds' in kwargs:
        bounds = kwargs.pop('bounds')
        for key in bounds:
            if hasattr(Vmodel, key):
                getattr(Vmodel, key).set(lb=bounds[key][0], ub=bounds[key][1])

    if overrides := kwargs.pop('model_overrides', None):
        apply_model_overrides(Vmodel, overrides)

    # Cleanup extra args
    extra_args = ['bg_model']
    for arg in extra_args:
        if arg in kwargs:
            kwargs.pop(arg)

    if verbosity > 1:
        print('Starting Fitting')
    fit = dl.fit(Vmodel, Vexp,t, 
                 noiselvl=noiselvl,
                 verbose=verbosity,
                 **kwargs)
    if verbosity > 1:
        print('Fit complete')

    fit.Bmodel = bg_model
    fit.dataset = dataset
    fit.Vexp = Vexp
    fit.t = t
    fit.mask = mask
    fit.Vmodel = Vmodel
    fit.pathways = None  # there are no dipolar pathways to plot
    fit.bg_pathways = pathways
    fit.background = fit.model

    return fit
