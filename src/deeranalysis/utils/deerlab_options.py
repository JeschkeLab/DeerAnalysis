from itertools import combinations

import deerlab as dl
import plotly.graph_objs as go
import plotly.express.colors as colors
from plotly.subplots import make_subplots
import numpy as np
import xarray as xr

from deeranalysis.utils.database import get_link_pathways


def distance_axis(r_min, r_max, mode="step", step=0.025, points=100):
    """Distances from `r_min` to `r_max` in nm, with a fixed `step` or number of `points` depending on the `mode`."""
    if mode == "points":
        return np.linspace(r_min, r_max, points)
    return np.arange(r_min, r_max + step / 2, step)


regparam_options = [
    {"label": "Akaike information criterion (AIC)", "value": "aic"},
    {"label": "Bayesian information criterion (BIC)", "value": "bic"},
    {"label": "Generalized cross-validation (GCV)", "value": "gcv"},
    {"label": "L-curve minimum-radius method (LR)", "value": "lr"},
    {"label": "L-curve maximum curvature method (LC)", "value": "lc"},
    {"label": "Empirical Bayesian method (EB)", "value": "eb"}
]

#: "link" are two pathways which are equally likely, so that they have the same amplitude
experiment_type_options = [
    {"label": "Single Pathway", "value": "single", "deernet": "deer", "max_pathways": 1, "delays": []},
    {"label": "4-pulse DEER", "value": "4pDEER", "model": "ex_4pdeer", "deernet": "deer", "max_pathways": 4, "link": [2, 3], "delays": ['tau1', 'tau2']},
    {"label": "3-pulse DEER", "value": "3pDEER", "model": "ex_3pdeer", "max_pathways": 2, "delays": ['tau1']},
    {"label": "5-pulse DEER", "value": "5pDEER", "model": "ex_fwd5pdeer", "max_pathways": 5, "recommended_pathways": [5], "link": [2, 3], "delays": ['tau1', 'tau2', 'tau3']},
    {"label": "RIDME", "value": "RIDME", "model": "ex_ridme", "deernet": "ridme", "max_pathways": 4, "link": [2, 3], "delays": ['tau1', 'tau2']},
    {"label": "SIFTER", "value": "SIFTER", "model": "ex_sifter", "max_pathways": 3, "delays": ['tau1', 'tau2']},
    {"label": "DQC", "value": "DQC", "model": "ex_dqc", "max_pathways": 3, "link": [2, 3], "delays": ['tau1', 'tau2', 'tau3']},
    ]

#: Experiment types which DeerNet has networks for
deernet_experiments = [option['value'] for option in experiment_type_options if 'deernet' in option]

def get_experiment_option(dataset, default='single'):
    """The experiment_type_options entry of a dataset, or that of the default type if it does not have a type."""
    exp_type = dataset.attrs.get('seq_name') or dataset.attrs.get('exp_type') or default
    for option in experiment_type_options:
        if option['value'] == exp_type:
            return option
    raise ValueError(f"Experiment type {exp_type} not recognized. Please specify a valid experiment type ({', '.join(o['value'] for o in experiment_type_options)}).")


def dataset_pathways(dataset, pathways):
    """The subset of the selected pathways which exist for the experiment of a dataset."""
    option = get_experiment_option(dataset)
    if option['max_pathways'] == 1:
        return [1]
    valid = [int(p) for p in pathways if p <= option['max_pathways']]
    if not valid:
        raise ValueError(f"None of the selected pathways {list(pathways)} exist for {option['label']}. Please also select one of pathways 1-{option['max_pathways']}.")
    return valid


def experiment_info(option, dataset, pathways, **kwargs):
    """The DeerLab experiment of a dataset, using its delays (in ns), or None for single-pathway data."""
    if 'model' not in option:
        return None
    delays = [dataset.attrs[d] / 1e3 for d in option['delays']]
    return getattr(dl, option['model'])(*delays, pathways=pathways, **kwargs)


def link_pathways(model, dataset, enabled=None):
    """
    Give equally likely pathways, e.g. 2 and 3, a single amplitude 'lam23', if the model of a dataset has both.

    By default, this depends on the setting for it.
    """
    pair = get_experiment_option(dataset).get('link')
    enabled = get_link_pathways() if enabled is None else enabled
    if not pair or not enabled or any(f'lam{p}' not in model.signature for p in pair):
        return model
    a, b = pair
    model = dl.link(model, **{f'lam{a}{b}': [f'lam{a}', f'lam{b}']})
    getattr(model, f'lam{a}{b}').set(description=f'Amplitude of pathways #{a} and #{b}')
    return model


def add_linked_amplitudes(fit, pathways, suffix=''):
    """Add the amplitude of each pathway, e.g. 'lam2' and 'lam3', to a fit in which these are linked as 'lam23'."""
    for a, b in combinations(sorted(pathways), 2):
        for name in (f'lam{a}{b}{suffix}', f'lam{a}{b}'):  # without suffix if it is also linked between datasets
            if hasattr(fit, name):
                setattr(fit, f'lam{a}{suffix}', getattr(fit, name))
                setattr(fit, f'lam{b}{suffix}', getattr(fit, name))
                break


def background_only_model(dataset, bg_model, pathways=None):
    """
    Model of a signal with only a background, which decays from the refocusing time of each pathway.

    Returns the model and the pathways it uses. By default these are pathway 1 and the experiment's recommended ones.
    """
    option = get_experiment_option(dataset)
    pathways = dataset_pathways(dataset, pathways or [1, *option.get('recommended_pathways', [])])
    model = link_pathways(dl.dipolarbackgroundmodel(experiment_info(option, dataset, pathways), bg_model), dataset)
    if 'model' not in option:
        model.reftime.freeze(0)  # unknown without an experiment, and can't be told apart from the signal's scale
    if 'lam' not in bg_model.signature:
        for name in model.signature:
            if name == 'mod' or name.startswith('lam'):
                getattr(model, name).freeze(0)  # has no effect on these backgrounds other than scaling the signal
    return model, pathways


background_models = [
    {'label': 'None', 'value': 'none'},
    {'label': 'Hom. 3D', 'value': 'bg_hom3d'},
    {'label': 'Hom. 3D - Excl. Vol.', 'value': 'bg_hom3dex'},
    {'label': 'Hom. Fractal Geom.', 'value': 'bg_homfractal'},
    # These models require complex input data which is not currently supported by the app, so they are commented out for now. They can be added back in the future if complex data support is added.
    # {'label': 'Hom. 3D - Phase shift', 'value': 'bg_hom3d_phase'},
    # {'label': 'Hom. 3D - Excl. Vol.,  Phase shift', 'value': 'bg_hom3dex_phase'},
    # {'label': 'Hom. Fractal Geom., Phase shift', 'value': 'bg_homfractal_phase'},    
    {'label': 'Exponential', 'value': 'bg_exp'},
    {'label': 'Stretched Exponential', 'value': 'bg_strexp'},
    {'label': 'Sum of 2 Stretched Exp.', 'value': 'bg_sumstrexp'},
    {'label': 'Prod of 2 Stretched Exp.', 'value': 'bg_prodstrexp'},
    {'label': '1st order polynomial.', 'value': 'bg_poly1'},
    {'label': '2nd order polynomial.', 'value': 'bg_poly2'},
    {'label': '3rd order polynomial.', 'value': 'bg_poly3'},
]

parametric_models = [
        {'label': '1 Gaussian', 'value': 'dd_gauss'},
        {'label': '2 Gaussians', 'value': 'dd_gauss2'},
        {'label': '3 Gaussians', 'value': 'dd_gauss3'},
        {'label': '1 3D Rice', 'value': 'dd_rice'},
        {'label': '2 3D Rice', 'value': 'dd_rice2'},
        {'label': '3 3D Rice', 'value': 'dd_rice3'},
        {'label': 'Generalized Gaussian', 'value': 'dd_gengauss'},
        {'label': 'Skew Gaussian', 'value': 'dd_skewgauss'},
        {'label': 'Worm Chain', 'value': 'dd_wormchain'},
        {'label': 'Gaussian Worm Chain', 'value': 'dd_wormcgauss'},
        {'label': 'Random Coil', 'value': 'dd_randcoil'}
]
colour_scheme_dark = ['#7C37DB','#DB7C17','#166122','#1785DB','#DB1766']
colour_scheme_light = ['#A787D6',"#EDA659",'#67B875','#6BB5E8','#E867A8']



def resolve_plot_template(color_scheme=None, plot_theme=None):
    """
    Returns the Plotly template string to use based on the UI color scheme
    and the user's explicit plot theme preference.

    If plot_theme is "auto" or None, the template follows the UI color scheme
    (plotly_dark for dark mode, plotly_white for light mode).
    Otherwise, the user-chosen theme is used as-is, combined with the compact
    layout adjustments defined at app startup.
    """
    if plot_theme and plot_theme != "auto":
        return f"{plot_theme}+compact"
    return "plotly_dark+compact" if color_scheme == "dark" else "plotly_white+compact"

def plotly_goodness_of_fit(results=None, index=None, legend_pos = 'right'):
    """
    Returns a plotly version of the goodness of fit plot for a DeerLab fit result object `dl.plot(gof=True)`.

    Three Plots:
    1. Plot of residuals. along with the estimated noise level (±2σ) as dashed lines and mean value as a dotted line.
    2. Histogram of residuals with an overlaid normal distribution fit.
    3. Auto-correlation of residuals with confidence intervals for white noise.
    """

    # Make a 3-column subplot in plotly
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    fig = make_subplots(rows=1, cols=3, subplot_titles=["Residuals", "Residuals Histogram", "Residuals Autocorrelation"],
                        horizontal_spacing=0.01)

    if results is None:
        # If no results provided, return empty plots with titles
        return fig

    idx = index if index is not None else 0
    t         = results.t[idx]         if isinstance(results.t, list)         else results.t
    residuals = results.residuals[idx] if isinstance(results.residuals, list) else results.residuals
    noiselvl  = results.noiselvl[idx]  if isinstance(results.noiselvl, (list,np.ndarray))  else results.noiselvl

    data_color =  colour_scheme_light[0] #"#3409b6"  # Default plotly blue
    grey_color = "#ACACAC"  # Grey for confidence intervals

    # Plot 1: Residuals with noise level and mean
    fig.add_trace(go.Scatter(x=t, y=residuals, mode='markers', name='Residuals', line={'color':data_color}), row=1, col=1)
    fig.add_trace(go.Scatter(x=t, y=2*noiselvl*np.ones_like(t), mode='lines', name='2σ', line=dict(dash='dash',color=grey_color),showlegend=False), row=1, col=1)
    fig.add_trace(go.Scatter(x=t, y=-2*noiselvl*np.ones_like(t),fill='tonexty', mode='lines', name='±2σ', line=dict(color=grey_color)), row=1, col=1)
    # fig.add_trace(go.Scatter(x=results.dataset.t, y=np.mean(results.residuals)*np.ones_like(results.dataset.t), mode='lines', name='Mean', line=dict(dash='dot')), row=1, col=1)
    fig.update_xaxes(title_text="Time (µs)", row=1, col=1)

    # Plot 2: Histogram of residuals with normal distribution fit
    norm_residuals = (residuals - np.mean(residuals)) / np.std(residuals)
    hist_data = np.histogram(norm_residuals, bins=20,range=(-4,4), density=True)
    x_hist = (hist_data[1][:-1] + hist_data[1][1:]) / 2  # Bin centers
    x = np.linspace(-4, 4, 100)
    y_hist = hist_data[0]
    fig.add_trace(go.Bar(x=x_hist, y=y_hist, name='Residuals',marker={'color':data_color}), row=1, col=2)
    fig.add_trace(go.Scatter(x=x, y=(1/np.sqrt(2*np.pi))*np.exp(-0.5*x**2), mode='lines', name='Normal Fit', showlegend=True), row=1, col=2)
    fig.update_yaxes(visible=False, row=1, col=2)

    fig.update_xaxes(range=[-4, 4],title_text="Normalized Residuals", row=1, col=2)


    # Plot 3: Autocorrelation of residuals with confidence intervals
    maxLag = len(norm_residuals)-1
    acorr = np.correlate(residuals, residuals, mode='full')
    #normed
    acorr = acorr / np.dot(residuals, residuals)
    lags = np.arange(-len(residuals)+1, len(residuals))
    acorr = acorr[lags>-0.5]
    lags = lags[lags>-0.5]
    fig.add_trace(go.Scatter(x=lags, y=acorr, mode='lines', name='Residuals', line={'color':data_color}), row=1, col=3)
    threshold = 1.96/np.sqrt(len(residuals))
    fig.add_trace(go.Scatter(x=lags, y=threshold*np.ones_like(lags), fill=None, mode='lines', line=dict(color=grey_color),showlegend=False), row=1, col=3)
    fig.add_trace(go.Scatter(x=lags, y=-threshold*np.ones_like(lags), fill='tonexty', mode='lines', name='White Noise Confidence Region', line=dict(color=grey_color)), row=1, col=3,)

    # Set lower x lim
    fig.update_xaxes(range=[-0.5, maxLag],title_text="Lags", row=1, col=3)
    fig.update_yaxes(visible=False, row=1, col=3)

    if legend_pos == 'bottom':
        fig.update_layout(showlegend=True,
                            legend=dict(orientation="h",
                                        yanchor="bottom",
                                        xanchor="center",
                                        y=-0.35,
))
    else:
        fig.update_layout(showlegend=True,
                        legend=dict(orientation="v",
                                    yanchor="top",
                                    xanchor="right",))

    return fig


def plotly_comparison(results, titles=None, offset=0.3, ci=95, show_ci=True, show_bg=True):
    """
    Compares multiple fits or datasets by plotting their time domain data and distance distributions
    in a single plotly figure with two subplots.

    Parameters
    ----------
    results : list of dl.FitResult or dict
        Each dict should have keys: 't', 'V', 'model', 'r', 'P', optionally 'PUncert'.
    titles : list of str, optional
    offset : float
        Vertical spacing between adjacent datasets in the time domain plot.
    ci : int
        Confidence interval percentage to display (e.g. 95).
    show_ci : bool
        Whether to show the uncertainty bands on the distance distribution.
    
    show_bg : bool
        Whether to show the background fit in the time domain plot (if available).
    """
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    
    fig = make_subplots(rows=1, cols=2, subplot_titles=["Time Domain", "Distance Distribution"], horizontal_spacing=0.1,)
    
    # If no fits provided, return empty figure with titles
    if results is None or len(results) == 0:
        return fig
    
    if titles is None:
        titles = [f"Fit {i+1}" for i in range(len(results))]

    # Set axes labels
    fig.update_xaxes(title_text="Time (µs)", row=1, col=1)
    fig.update_yaxes(title_text="Signal (a.u.)", row=1, col=1)
    fig.update_xaxes(title_text="Distance (nm)", row=1, col=2)
    fig.update_yaxes(title_text="P(r) (nm⁻¹)", row=1, col=2)

    vspacing = np.arange(len(results)) * offset

    for i, res in enumerate(results):
        if isinstance(res, dl.FitResult):
            data_t = res.dataset.t.values
            data_V = res.Vexp + vspacing[i]
            data_model = (res.model + vspacing[i]) if res.model is not None else None
            r = res.r if hasattr(res, 'r') else None
            P = res.P if hasattr(res, 'P') else None
            PUncert = (res.PUncert.ci(ci) if show_ci else None) if (hasattr(res, 'PUncert') and res.PUncert is not None and P is not None) else None
            model_t = res.model_t if hasattr(res,'model_t') else data_t
            background = res.bg + vspacing[i] if hasattr(res,'bg') else None
        elif isinstance(res, dict):
            data_t = res['t']
            data_V = res['V'] + vspacing[i]
            raw_model = res.get('model')
            data_model = (raw_model + vspacing[i]) if raw_model is not None else None
            r = res.get('r')
            P = res.get('P')
            if 'PUncert' in res and res['PUncert'] is not None and show_ci and P is not None:
                if isinstance(res['PUncert'], dl.UQResult):
                    PUncert = res['PUncert'].ci(ci)
                else:
                    PUncert = res['PUncert']
            else:
                PUncert = None
            model_t = res['model_t'] if 'model_t' in res else data_t
            background = res.get('background') + vspacing[i] if 'background' in res and res['background'] is not None else None
        else:
            raise ValueError("Each fit result must be either a dl.FitResult, xr.DataArray or a dict. Invalid type: {}".format(type(res)))

        if data_model is not None and len(model_t) != len(data_model):
            raise ValueError(f"Length of model_t ({len(model_t)}) does not match length of data_model ({len(data_model)}). Please ensure that model_t and model have the same length.")
        fig.add_trace(go.Scatter(
            x=data_t, y=data_V, mode='markers', name='Data',
            legendgroup=titles[i], legendgrouptitle_text=titles[i],
            marker={'color': colour_scheme_light[i]}), row=1, col=1)
        if background is not None and show_bg:
            fig.add_trace(go.Scatter(x=model_t, y=background, mode='lines', name='Background', legendgroup=titles[i],legendgrouptitle_text=titles[i], line={'color':colour_scheme_dark[i],'dash':'dash'}), row=1, col=1)
        if data_model is not None:
            fig.add_trace(go.Scatter(x=model_t, y=data_model, mode='lines', name='Model', legendgroup=titles[i], line={'color': colour_scheme_dark[i]}), row=1, col=1)

        if r is not None and P is not None:
            fig.add_trace(go.Scatter(x=r, y=P, mode='lines', name='P(r)', legendgroup=titles[i], line={'color': colour_scheme_dark[i]}), row=1, col=2)
            if PUncert is not None:
                ci_label = f"{ci}% CI"
                fig.add_trace(go.Scatter(x=r, y=PUncert[:, 0], mode='lines', line=dict(width=0), legendgroup=titles[i], showlegend=False, hoverinfo='skip'), row=1, col=2)
                fig.add_trace(go.Scatter(x=r, y=PUncert[:, 1], mode='lines', line=dict(width=0, color=colour_scheme_light[i]), legendgroup=titles[i], fill='tonexty', name=ci_label), row=1, col=2)

    return fig

def autofit_colour(index):
    """Colour of a fit in the autofit plot and table."""
    palette = colour_scheme_dark + colors.qualitative.Dark24
    return palette[index % len(palette)]


def plotly_autofit(results=None, selection=()):
    """
    Overlay several fits of the same dataset in the time and distance domain.

    Parameters
    ----------
    results : dict, optional
        The data `t` and `V`, and a list of `fits` with `name`, `t`, `model`, `background`, `r`, `P_model` and the
        confidence interval `ci` of P(r).
    selection : list of int
        Indices of the fits to plot.
    """
    fig = make_subplots(rows=1, cols=2, subplot_titles=["Time Domain", "Distance Distribution"], horizontal_spacing=0.1)
    fig.update_layout(showlegend=False)  # the table shows the colours of the fits
    fig.update_xaxes(title_text="Time (µs)", row=1, col=1)
    fig.update_yaxes(title_text="Signal (a.u.)", row=1, col=1)
    fig.update_xaxes(title_text="Distance (nm)", row=1, col=2)
    fig.update_yaxes(title_text="P(r) (nm⁻¹)", row=1, col=2)
    if not results:
        return fig

    fig.add_scatter(x=results["t"], y=results["V"], mode="markers", name="Data", marker={"color": "gray", "size": 4},
                    row=1, col=1)
    for i in selection:
        fit = results["fits"][i]
        style = {"name": fit["name"], "mode": "lines"}
        line = {"color": autofit_colour(i), "width": 2}
        fill = "rgba({}, {}, {}, 0.12)".format(*colors.hex_to_rgb(line["color"]))
        lower, upper = np.transpose(fit["ci"])
        fig.add_scatter(x=fit["t"], y=fit["model"], line=line, **style, row=1, col=1)
        fig.add_scatter(x=fit["t"], y=fit["background"], line={**line, "width": 1, "dash": "dash"}, **style,
                        row=1, col=1)
        fig.add_scatter(x=fit["r"] + fit["r"][::-1], y=[*upper, *lower[::-1]], fill="toself", fillcolor=fill,
                        line={"width": 0}, hoverinfo="skip", **style, row=1, col=2)
        fig.add_scatter(x=fit["r"], y=fit["P_model"], line=line, **style, row=1, col=2)
    return fig


def plotly_deerlab(fitresult=None, orientation='h', index=None,
                    showPathways=False, showPopulation=False,linewidth=3,
                    background_only=False):

    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    if background_only:
        fig = make_subplots(rows=1, cols=1, subplot_titles=["Time Domain"])
        fig.update_xaxes(title_text="Time (µs)", row=1, col=1)
        fig.update_yaxes(title_text="Signal (a.u.)", row=1, col=1)
    elif orientation == 'h':
        fig = make_subplots(rows=1, cols=2, subplot_titles=["Time Domain", "Distance Distribution"], horizontal_spacing=0.1)
        fig.update_xaxes(title_text="Time (µs)", row=1, col=1)
        fig.update_yaxes(title_text="Signal (a.u.)", row=1, col=1)
        fig.update_xaxes(title_text="Distance (nm)", row=1, col=2)
        fig.update_yaxes(title_text="P(r) (nm⁻¹)", row=1, col=2)

    else:
        fig = make_subplots(rows=2, cols=1, subplot_titles=["Time Domain", "Distance Distribution"], vertical_spacing=0.1)
        fig.update_xaxes(title_text="Time (µs)", row=1, col=1)
        fig.update_yaxes(title_text="Signal (a.u.)", row=1, col=1)
        fig.update_xaxes(title_text="Distance (nm)", row=2, col=1)
        fig.update_yaxes(title_text="P(r) (nm⁻¹)", row=2, col=1)


    if fitresult is None:
        return fig

    Ps_pop   = None
    UQs_pop  = None
    P_factor = 1.0

    if isinstance(fitresult, dl.FitResult):
        idx = index if index is not None else 0
        
        data_t     = fitresult.t[idx]     if isinstance(fitresult.t, list)     else fitresult.t
        data_V     = fitresult.Vexp[idx]  if isinstance(fitresult.Vexp, list)  else fitresult.Vexp
        pathways = fitresult.pathways if hasattr(fitresult,'pathways') else None
        model_t    = data_t
        if pathways is not None:
            data_model = fitresult.model[idx] if isinstance(fitresult.model, list) else fitresult.model
            r          = fitresult.r
        else:
            data_model = None
            r           = None
        if (hasattr(fitresult,'bg') and isinstance(fitresult.bg, list)):
            background = fitresult.bg[idx]
        elif hasattr(fitresult,'bg') and fitresult.bg is not None:
            background = fitresult.bg
        elif background_only and hasattr(fitresult, 'background') and fitresult.background is not None:
            background = fitresult.background[idx] if isinstance(fitresult.background, list) else fitresult.background
        elif background_only and hasattr(fitresult, 'model') and fitresult.model is not None:
            background = fitresult.model[idx] if isinstance(fitresult.model, list) else fitresult.model
        else:
            background = None

        if hasattr(fitresult, 'P') and isinstance(fitresult.P, list) and fitresult.P is not None:
            P  = fitresult.P[idx]
            PUncert = fitresult.PUncert[idx]
            if isinstance(P, dict) and 'sum' in P:
                Ps_pop = P
                P = P['sum']
                if hasattr(fitresult, 'PUQ'):
                    UQs_pop = PUncert['UQs']
                    P_factor = PUncert['factor']
                else:
                    UQs_pop = None
                    P_factor = 1.0
                PUncert = UQs_pop['sum'] if UQs_pop is not None else None
        elif hasattr(fitresult, 'P'):
            P       = fitresult.P
            PUncert = fitresult.PUncert.ci(95) if hasattr(fitresult,'PUncert') else None
        else:
            print("Warning: FitResult does not contain P or PUQ attributes. Distance distribution will not be plotted.")
            P = None
            PUncert = None


        if hasattr(fitresult,"mod") and showPathways:
            raise ValueError("showPathway requires multi-pathway fitting")
        elif hasattr(fitresult,"pathways") and showPathways and not showPopulation:
            pathways_for_idx = fitresult.pathways[idx] if isinstance(fitresult.pathways[0], list) else fitresult.pathways
            is_multi_dataset = isinstance(fitresult.pathways[0], list)
            dataset_suffix = f"_{idx+1}" if is_multi_dataset else ""
            if len(pathways_for_idx)==1:
                lams = [getattr(fitresult,f"mod{dataset_suffix}")]
                reftimes = [getattr(fitresult,f"reftime{dataset_suffix}")]
            else:
                lams           = [getattr(fitresult,f"lam{i}{dataset_suffix}") for i in pathways_for_idx]
                reftimes       = [getattr(fitresult,f"reftime{i}{dataset_suffix}") for i in pathways_for_idx]
            pathway_labels = [f'Pathway #{i}' for i in pathways_for_idx]
            cmap           = colors.qualitative.T10
        elif hasattr(fitresult,"pathways") and showPathways and showPopulation:
            if len(fitresult.pathways[idx])==1:
                lams = [getattr(fitresult,f"mod_{idx+1}")]
                reftimes = [getattr(fitresult,f"reftime_{idx+1}")]
            else:
                lams           = [getattr(fitresult,f"lam{i}_{idx+1}") for i in fitresult.pathways[idx]]
                reftimes       = [getattr(fitresult,f"reftime{i}_{idx+1}") for i in fitresult.pathways[idx]]
            pathway_labels = [f'Pathway #{i}' for i in fitresult.pathways[idx]]
            cmap           = colors.qualitative.T10

    elif isinstance(fitresult,xr.DataArray):
        n_fits = 1
        data_t = fitresult.t.values
        data_V = fitresult.values
        data_V = data_V.real
        data_V = data_V / np.max(np.abs(data_V))
        data_model = None
        P = None
        PUncert = None
        r = None
        background = None
    elif isinstance(fitresult, dict):
        idx = index if index is not None else 0
        data_t = fitresult['t'][idx] if isinstance(fitresult['t'], list) else fitresult['t']
        data_V = fitresult['V'][idx] if isinstance(fitresult['V'], list) else fitresult['V']
        data_model = fitresult['model'] if 'model' in fitresult else None
        if 'model_t' in fitresult and fitresult['model_t'] is not None:
            model_t = fitresult['model_t'][idx] if isinstance(fitresult['model_t'], list) else fitresult['model_t']
        else:
            model_t = data_t
        P = fitresult['P'] if 'P' in fitresult else None
        if 'PUncert' in fitresult and fitresult['PUncert'] is not None:
            if isinstance(fitresult['PUncert'], dl.UQResult):
                PUncert = fitresult['PUncert'].ci(95)
            else:
                PUncert = fitresult['PUncert']
        else:
            PUncert = None
        r = fitresult['r'] if 'r' in fitresult else None
        background = fitresult['background'] if 'background' in fitresult else None
    else:
        raise ValueError("fitresult must be either a DeerLab FitResult object or an xarray DataArray, not {}".format(type(fitresult)))
    i=0
    fig.add_trace(go.Scatter(
            x=data_t, y=data_V, mode='markers', name='Data',
            line={'color':colour_scheme_light[i], 'width':linewidth}), row=1, col=1)
    if background is not None:
        fig.add_trace(go.Scatter(x=model_t, y=background, mode='lines', name='Background', line={'color':colour_scheme_dark[i],'dash':'dash', 'width':linewidth}), row=1, col=1)
    
    if data_model is not None and not showPathways:
        fig.add_trace(go.Scatter(x=model_t, y=data_model, mode='lines', name='Model', line={'color':colour_scheme_dark[i], 'width':linewidth}), row=1, col=1)
    elif data_model is not None and background is not None:
        for (lam,reftime,c,label) in zip(lams,reftimes,cmap,pathway_labels):
            Vpath = (1-np.sum(lams)+lam*dl.dipolarkernel(model_t-reftime,r)@P) * (background/(1-np.sum(lams)))
            fig.add_trace(go.Scatter(x=model_t,y=Vpath,mode='lines',name=label,line={'color':c, 'width':linewidth}),row=1,col=1)
    elif data_model is not None and background is None:
        for (lam,reftime,c,label) in zip(lams,reftimes,cmap,pathway_labels):
            Vpath = (1-np.sum(lams)+lam*dl.dipolarkernel(model_t-reftime,r)@P)
            fig.add_trace(go.Scatter(x=model_t,y=Vpath,mode='lines',name=label,line={'color':c, 'width':linewidth}),row=1,col=1)

    if background_only: # If we're only showing the background, we don't need to plot the distance distribution, so we can return the figure here.
        return fig

    if P is not None and showPopulation and Ps_pop is not None:
        pop_letters = [k for k in Ps_pop if k != 'sum']
        for letter in pop_letters:
            fig.add_trace(go.Scatter(x=r, y=Ps_pop[letter], mode='lines', name=f'Pop. {letter}',line={'width':linewidth}), row=1, col=2)
            color = fig.data[-1].line.color
            if UQs_pop is not None and letter in UQs_pop:
                ci_pop = UQs_pop[letter].ci(95) * P_factor
                fig.add_trace(go.Scatter(x=r, y=ci_pop[:,0], mode='lines', line=dict(width=0), showlegend=False, hoverinfo='skip'), row=1, col=2)
                fig.add_trace(go.Scatter(x=r, y=ci_pop[:,1], mode='lines', line=dict(width=0, color=color), fill='tonexty', showlegend=True, hoverinfo='skip', name='95% CI'), row=1, col=2)
        fig.add_trace(go.Scatter(x=r, y=P, mode='lines', name='Sum', line={'color': colour_scheme_dark[i]}), row=1, col=2)
    elif P is not None:
        fig.add_trace(go.Scatter(x=r, y=P, mode='lines', name='P(r)', line={'color':colour_scheme_dark[i],'width':linewidth}), row=1, col=2)
    if PUncert is not None:
        ci = (PUncert.ci(95) * P_factor) if isinstance(PUncert, dl.UQResult) else PUncert
        fig.add_trace(go.Scatter(x=r, y=ci[:,0], mode='lines', line=dict(width=0),showlegend=False, hoverinfo='skip'), row=1, col=2)
        fig.add_trace(go.Scatter(x=r, y=ci[:,1], mode='lines', line=dict(width=0,color=colour_scheme_light[i]), fill='tonexty', name='95% CI'), row=1, col=2)

    return fig
    

def fit_to_dict(fit,background_only=False):
    """Takes a fit objects and converts it to a dictionary for storage in the database."""
    output = {}
    if isinstance(fit, dl.FitResult):
        if hasattr(fit, 'Bmodel'):
            output['engine'] = 'DeerLab'
            output['bg_model'] = fit.Bmodel.name if fit.Bmodel else None
            if hasattr(fit, 'Pmodel') and fit.Pmodel is not None:
                output['fit_type'] = 'Parametric'
                output['dist_model'] = fit.Pmodel.name
            elif background_only:
                output['fit_type'] = 'Background'
                output['dist_model'] = None
            else:
                output['fit_type'] = 'Non-Parametric'
                output['dist_model'] = None

            if hasattr(fit,'bg') and fit.bg is not None:
                output['background'] = fit.bg.tolist()
            elif hasattr(fit,'Bmodel') and hasattr(fit,'bg')and fit.bg is None:
                output['background'] = None
            else:
                output['background'] = None
            if background_only:
                output['pathways'] = fit.bg_pathways
            else:
                output['pathways'] = fit.Vmodel.pathways
        else:
            output['bg_model'] = 'Neural Network'
            output['fit_type'] = 'Neural Network'
            output['engine'] = 'DeerNet'
            output['dist_model'] = None
            output['pathways'] = [1]
            output['background'] = fit.bg.tolist() if hasattr(fit,'bg') and fit.bg is not None else None

    output['t'] = fit.t.tolist() if fit.t is not None else None
    if background_only:
        output['model'] = None
        output['background'] = fit.model.tolist() if fit.model is not None else None
        output['P_model'] = None
        output['r'] = None
        output['PUncert'] = None
    else:
        output['model'] = fit.model.tolist() if fit.model is not None else None
        output['P_model'] = fit.P.tolist() if fit.P is not None else None
        output['r'] = fit.r.tolist() if fit.r is not None else None
        output['PUncert'] = fit.PUncert.to_dict() if fit.PUncert is not None else None
    output['model_description'] = fit.__str__() if fit is not None else None
    output['data'] = dl.json_dumps(fit) if fit is not None else None
    return output
    
    
# def dists_stats_to_list(dist_stats, dist_uncert,ci=95):
#     """Converts the distance distribution statistics to a list of dictionaries for display in the table."""
#     stats = list(dist_stats.keys())

#     Output = []
#     for stat in stats:
#         row = []
#         key = stat
#         row.append(stat)
#         if isinstance(dist_stats[stat], (int, float)):

#             row.append(f"{dist_stats[stat]:.3f}")
#         elif isinstance(dist_stats[stat], (list, np.ndarray)):
#             row.append(", ".join([f"{x:.3f}" for x in dist_stats[stat]]))
            
#         if dist_uncert is not None and key in dist_uncert and dist_uncert[key] is not None:
#             lb,ub = dist_uncert[key].ci(ci)
#             row.append(f"[{lb:.3f}, {ub:.3f}]")
#         else:
#             row.append("N/A")
#         Output.append(row)
#     return Output

def dists_stats_to_list(dist_stats, dist_uncert, ci=95):
    """Converts distance distribution statistics to a JSON-serializable dict of key scalar statistics."""
    KEY_STATS = ['mean', 'median', 'mode', 'std', 'iqr', 'skewness', 'kurtosis']
    output = {}
    for key in KEY_STATS:
        if key not in dist_stats:
            continue
        val = dist_stats[key]
        entry = {'value': float(val)}
        if dist_uncert is not None and key in dist_uncert and dist_uncert[key] is not None:
            lb, ub = dist_uncert[key].ci(ci)
            entry['ci'] = [float(lb), float(ub)]
        else:
            entry['ci'] = None
        output[key] = entry
    return output

def name_dataset_from_dict(dataset_dict):
    """Creates a name for the fit based on the dataset and fit parameters."""

    if dataset_dict['fit_type'] == 'Neural Network':
        el1 = f"DeerNet"
    elif dataset_dict['fit_type'] == 'Parametric':
        el1 = f"{dataset_dict['dist_model']}"
    elif dataset_dict['fit_type'] == 'Population':
        el1 = f"Population Fit"
    elif dataset_dict['fit_type'] == 'Non-Parametric Global':
        el1 = f"Global Fit"
    elif dataset_dict['fit_type'] == 'Background':
        el1 = f"{dataset_dict['bg_model']} Background Fit"
    else:
        el1 = f"Non-Parametric"

    if dataset_dict['pathways'] is not None:
        el2 = str([f"{p}" for p in dataset_dict['pathways']])
        return f"{el1}-{el2}"
    else:
        el2 = ""
        return f"{el1}"

    


def _safe_float(val):
    """Convert a possibly-array / possibly-inf value to a Python float, or None."""
    if val is None:
        return None
    try:
        v = float(np.atleast_1d(val)[0])
        return v if np.isfinite(v) else None
    except Exception:
        return None


def model_params_to_dict(model, existing_overrides=None):
    """
    Serialisable dict of the scalar parameters of a DeerLab model, for the model edit modal.

    Values in existing_overrides are kept for the parameters which the model still has.
    """
    params = {}
    for name in model.signature:
        param = getattr(model, name, None)
        if name in ('t', 'P') or not hasattr(param, 'par0'):
            continue
        params[name] = {
            'par0': _safe_float(param.par0),
            'lb': _safe_float(param.lb),
            'ub': _safe_float(param.ub),
            'frozen': bool(param.frozen),
            'description': str(param.description or ''),
            'unit': str(param.unit or ''),
        }
        override = (existing_overrides or {}).get(name, {})
        params[name].update({k: override[k] for k in ('par0', 'lb', 'ub', 'frozen') if override.get(k) is not None})
    return params


def build_model_data(dataset, bg_model_name, pathways, r_range,
                     p_model_name=None, existing_overrides=None, p_model=None):
    """
    Build a serialisable dict of the dipolar model parameters for the modal.

    Parameters
    ----------
    dataset : xarray.DataArray
        Loaded dataset (must have .t coords and .attrs with tau values).
    bg_model_name : str or None
        DeerLab background model name (e.g. ``'bg_hom3d'``) or ``'none'``.
    pathways : list of int
        Pathway indices to include.
    r_range : list of float or None
        [r_min, r_max] in nm. ``None`` → background-only fit.
    p_model_name : str or None
        DeerLab distance-distribution model name (e.g. ``'dd_gauss'``).
        ``None`` → non-parametric (model-free) fit.
    existing_overrides : dict or None
        Previously saved parameter overrides (``model-params-store`` data).
        Values for params that still exist in the new model are preserved so
        that changing background model or pathways does not reset unaffected
        parameters.

    Returns
    -------
    dict with keys ``'params'``, ``'exp_type'``, ``'bg_model'``,
    ``'p_model'``, ``'pathways'``.
    """
    t = dataset.t.values
    if t.max() > 500:
        t = t / 1e3  # ns → µs

    if r_range is not None:
        r = distance_axis(*r_range)

    if r_range is None: # background only
        if bg_model_name is None or bg_model_name == 'none':
            raise ValueError("Background model must be specified for background-only fits.")
        Vmodel, pathways = background_only_model(dataset, getattr(dl, bg_model_name), pathways)
    else:
        pathways = dataset_pathways(dataset, pathways)
        exp_info = experiment_info(get_experiment_option(dataset), dataset, pathways)

        bg_model = (
            getattr(dl, bg_model_name, None)
            if bg_model_name and bg_model_name != 'none'
            else None
        )
        if p_model is None:
            p_model = getattr(dl, p_model_name, None) if p_model_name else None

        Vmodel = link_pathways(dl.dipolarmodel(t, r, experiment=exp_info, Bmodel=bg_model, Pmodel=p_model), dataset)

    return {
        'params': model_params_to_dict(Vmodel, existing_overrides),
        'exp_type': get_experiment_option(dataset)['value'],
        'bg_model': bg_model_name,
        'p_model': p_model_name,
        'pathways': pathways,
    }


def has_lcurve(fitresult):
    """Whether a fit searched for its regularization parameter. Background, parametric and fixed-value fits do not."""
    stats = getattr(fitresult, 'regparam_stats', None)
    return bool(stats) and len(stats['alphas_evaled']) > 0


def plotly_lcurve(fitresult=None, orientation='h'):
    """Returns a plotly figure with the L-curve data and the selected regularization parameter."""
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots



    if orientation == 'h':
        fig = make_subplots(rows=1, cols=2, subplot_titles=[r"α selection functional", "L-Curve"], horizontal_spacing=0.1)
        fig.update_xaxes(title_text="α Regularisation Parameter", type='log', row=1, col=1)
        fig.update_yaxes(title_text="Functional Value", row=1, col=1)
        fig.update_xaxes(title_text=r"||Kx - y||₂ (Residual Norm)", type='log', row=1, col=2)
        fig.update_yaxes(title_text=r"||Lx||₂ (Solution Norm)", type='log', row=1, col=2)
    else:
        fig = make_subplots(rows=2, cols=1, subplot_titles=[r"α selection functional", "L-Curve"], vertical_spacing=0.1)
        fig.update_xaxes(title_text="α Regularisation Parameter", type='log', row=1, col=1)
        fig.update_yaxes(title_text="Functional Value", row=1, col=1)
        fig.update_xaxes(title_text=r"||Kx - y||₂ (Residual Norm)", type='log', row=2, col=1)
        fig.update_yaxes(title_text=r"||Lx||₂ (Solution Norm)", type='log', row=2, col=1)

    if not has_lcurve(fitresult):
        return fig
    
    alphas = fitresult.regparam_stats['alphas_evaled'][1:]
    funcs = fitresult.regparam_stats['functional'][1:]

    res = fitresult.regparam_stats['residuals']
    pens = fitresult.regparam_stats['penalties']

    # Sort functional by alphas
    sort_idx_func = np.argsort(alphas)
    alphas = alphas[sort_idx_func]
    funcs = funcs[sort_idx_func]

    # Sort L-curve by residuals
    sort_idx_lcurve = np.argsort(res)
    res = res[sort_idx_lcurve]
    pens = pens[sort_idx_lcurve]
    alphas_lcurve = fitresult.regparam_stats['alphas_evaled'][sort_idx_lcurve]


    r1, c1 = (1, 1)
    r2, c2 = (1, 2) if orientation == 'h' else (2, 1)

    fig.add_trace(go.Scatter(x=alphas, y=funcs, mode='lines+markers', name='Functional', line={'color':colour_scheme_dark[0]}), row=r1, col=c1)
    fig.add_trace(
        go.Scatter(x=res, y=pens, mode='lines+markers', name='L-Curve', line={'color':colour_scheme_dark[1]},
                    customdata=alphas_lcurve,hovertemplate='||Kx - y||₂: %{x:.3e}   ||Lx||₂: %{y:.3e}. α: %{customdata:.3e}')
                , row=r2, col=c2)
    # Highlight the selected regularisation parameter on both plots
    selected_alpha = fitresult.regparam
    selected_idx = np.argmin(np.abs(alphas - selected_alpha))
    selected_idx_lcurve = np.argmin(np.abs(alphas_lcurve - selected_alpha))

    fig.add_trace(go.Scatter(x=[alphas[selected_idx]], y=[funcs[selected_idx]], mode='markers', name='Selected α', marker=dict(color=colour_scheme_light[0], size=10, symbol='x')), row=r1, col=c1)
    fig.add_trace(go.Scatter(
            x=[res[selected_idx_lcurve]], y=[pens[selected_idx_lcurve]], mode='markers', name='Selected α',
            marker=dict(color=colour_scheme_light[1], size=10, symbol='x'),
            customdata=[alphas_lcurve[selected_idx_lcurve]],
            hovertemplate='Residual Norm: %{x:.3e}<br>Solution Norm: %{y:.3e}<br>α: %{customdata:.3e}<extra></extra>'
        ), row=r2, col=c2)
    return fig

def plotly_dipolar_spectrum(fitresult=None, index=None, linewidth=3):
    """Returns a plotly figure with the Pake pattern data."""

    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    fig = make_subplots(rows=1, cols=1, subplot_titles=["Dipolar Spectrum (Background Divided)"], horizontal_spacing=0.1)
    fig.update_xaxes(title_text="Frequency (MHz)", row=1, col=1)
    fig.update_yaxes(title_text="Intensity (a.u.)", row=1, col=1)

    if fitresult is None:
        return fig

    if isinstance(fitresult, dl.FitResult):
        idx = index if index is not None else 0

        data_t     = fitresult.t[idx]     if isinstance(fitresult.t, list)     else fitresult.t
        data_V     = fitresult.Vexp[idx]  if isinstance(fitresult.Vexp, list)  else fitresult.Vexp
        model_t    = data_t

        if hasattr(fitresult, 'model'):
            data_model = fitresult.model[idx] if isinstance(fitresult.model, list) else fitresult.model

        if (hasattr(fitresult,'bg') and isinstance(fitresult.bg, list)):
            background = fitresult.bg[idx]
        elif hasattr(fitresult,'bg') and fitresult.bg is not None:
            background = fitresult.bg
        else:
            background = None
    else:
        raise ValueError("fitresult must be either a DeerLab FitResult object or an xarray DataArray, not {}".format(type(fitresult)))


    data_V_bg = data_V / background -1 if background is not None else data_V
    data_model_bg = data_model / background -1 if background is not None and data_model is not None else data_model

    data_V_bg_fft = np.fft.fftshift(np.fft.fft(data_V_bg))
    data_freqs = np.fft.fftshift(np.fft.fftfreq(len(data_t), d=(data_t[1]-data_t[0])))
    model_V_bg_fft = np.fft.fftshift(np.fft.fft(data_model_bg)) if data_model_bg is not None else None
    model_freqs = data_freqs if data_model_bg is not None else None
    
    fig.add_trace(go.Scatter(x=data_freqs, y=np.abs(data_V_bg_fft), mode='markers', name='Data', line={'color':colour_scheme_light[0], 'width':linewidth}), row=1, col=1)
    if data_model_bg is not None:
        fig.add_trace(go.Scatter(x=model_freqs, y=np.abs(model_V_bg_fft), mode='lines', name='Model', line={'color':colour_scheme_dark[0], 'width':linewidth}), row=1, col=1)

    fig.update_xaxes(range=[-15, 15], row=1, col=1)

    return fig