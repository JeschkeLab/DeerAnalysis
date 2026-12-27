import dash_mantine_components as dmc
from dash_iconify import DashIconify
from deeranalysis.utils.deerlab_options import regparam_options, plotly_deerlab, plotly_goodness_of_fit,plotly_lcurve,plotly_dipolar_spectrum,background_models,experiment_type_options
from deeranalysis.utils.database import get_session, Dataset, Fit
from deeranalysis.utils import dataarray_from_database_entry
from deeranalysis.components.warnings import number_of_warnings_card, number_of_warnings_children
from deeranalysis.utils.deerlab_fitwarnings import count_by_level, warnings_from_dict
from deeranalysis.components.help_modal import help_button
from dash import dcc, html, callback, Input, Output, State, ALL, MATCH, ctx, no_update
import deerlab as dl
import numpy as np
import re

# Used when no dataset is selected or its experiment type is not recognised
DEFAULT_MAX_PATHWAYS = max(e['max_pathways'] for e in experiment_type_options)

DEFAULT_FIT_RESULTS_CODE = """Fit Resuls will be displayed here after running the fit. \nThis can include parameters like mean distance, width, and any other relevant metrics."""


def notify(title, message, icon, color, position='top-center'):
    import dash
    dash.set_props('notification-container', {'sendNotifications': [dict(
        title=title, message=message,
        icon=DashIconify(icon=icon), color=color, duration=4000, position=position,
    )]})


def fit_save_download_buttons(page_id):
    return dmc.Group([
            dmc.Button("Add to Queue", id={"type":"run-fit-btn","page":page_id}, color="blue",variant='outline', className="mb-2 ms-1",leftSection=DashIconify(icon='material-symbols:play-arrow', width=20)),
            dmc.Button("Save Fit", id={"type":"save-fit-btn","page":page_id}, color="green",variant='outline', className="mb-2 ms-1", disabled=True, leftSection=DashIconify(icon='material-symbols:save', width=20)),
            dmc.Button("Download", id={"type":"download-fit-btn","page":page_id}, color="green",variant='outline', className="mb-2 ms-1", disabled=True, leftSection=DashIconify(icon='material-symbols:download', width=20)),
        ],gap="xs",)


def bootstrap_controls(page_id):
    """Bootstrap uncertainty toggle + sample-count input, placed next to the queue button.
    Enabled/disabled together via the shared toggle_bootstrap_samples callback below."""
    return dmc.InputWrapper(label="Bootstrap Uncertainty:", children=[
        dmc.Group([
            dmc.Switch(id={"type": "bootstrap-toggle", "page": page_id}, label=None, checked=False,size="lg", onLabel="ON", offLabel="OFF"),
            dmc.NumberInput(id={"type": "bootstrap-samples", "page": page_id}, value=250, min=10, max=2000, step=10,
                            disabled=True, w=110),
            help_button("bootstrap", marginTop="0px"),
    ], gap="xs", align="end")])

def compactness_controls(page_id):
    """
    A dmc component for a control that allows the user to toggle compactness on or off. The control consists of a switch and a help button. The switch is used to enable or disable compactness, and the help button provides additional information about compactness when clicked.
    """
    return dmc.InputWrapper(label="Compactness:", children=[
        dmc.Group([
            dmc.Switch(id={"type": "compactness-toggle", "page": page_id}, label=None, checked=False,size="lg", onLabel="ON", offLabel="OFF"),
            help_button("compactness", marginTop="0px"),
    ], gap="xs", align="end")])

def fit_name_input(page_id):
    """Text input for the fit name, used by the save-fit callback to name the saved fit.
    The store remembers the last auto-generated name so autofill_fit_name can tell whether the
    user has typed their own name."""
    return html.Div([
        dmc.TextInput(
                label="Fit Name",
                id={'type': 'fit-name-input', 'page': page_id},
                placeholder="Enter a name for the fit",
                value="",
                style={'width': '100%'},
            ),
        dcc.Store(id={'type': 'fit-name-auto', 'page': page_id}, data=""),
    ])

def create_fit_name(fit_type,bg_model, pathways, compactness, bootstrap):
    if fit_type == 'non-parametric':
        fit_label = 'NP'
    elif fit_type == 'background':
        fit_label = 'BG'
    elif fit_type == 'parametric':
        fit_label = 'P'
    elif fit_type == 'global':
        fit_label = 'G'
    elif fit_type == 'population':
        fit_label = 'POP'
    elif fit_type.lower() == 'deernet':
        fit_label = 'DN'
    else:
        fit_label = 'N/A'
    parts = [fit_label]
    if bg_model:
        parts.append(next((m['label'] for m in background_models if m['value'] == bg_model), bg_model))
    if pathways:
        parts.append("[" + ",".join(sorted(pathways, key=int))+"]")
    if compactness:
        parts.append("comp.")
    if bootstrap:
        parts.append("BS")
    return " - ".join(parts)


def autofill_fit_name(new_name, current_name, last_auto_name):
    """Returns (input value, auto-name store) for a page's fit-name autofill callback.
    The input is only overwritten while it is empty or still holds the previous auto-generated
    name, so a name the user typed themselves is kept."""
    if current_name and current_name != last_auto_name:
        return no_update, new_name
    return new_name, new_name

def validate_fit_name(name, dataset_id, suggest_new=False):
    """
    Checks a fit name against the database for a given dataset_id (or list of dataset_ids). If a fit with the same name already exists, returns an error message. 
    If suggest_new is True, returns a new suggested name by appending a number to the base name. If the name is valid, returns None.

    Parameters:
    -----------
    name: str
        The fit name to validate.
    dataset_id: int or list of int
        The dataset ID(s) to check against.
    suggest_new: bool, optional
        If True, suggests a new name if the given name already exists. Default is False.
    Returns:
    -----------
    bool
        True if the name is valid, False if it already exists
    str (optional)
        Suggested new name if the given name already exists and suggest_new is True.

    """
    name = (name or "").strip()
    if not name or not dataset_id:
        return (True, name or None) if suggest_new else None
    dataset_ids = dataset_id if isinstance(dataset_id, list) else [dataset_id]
    session = get_session()
    exists = session.query(Fit.id).filter(Fit.dataset_id.in_(dataset_ids), Fit.name == name).first() is not None
    session.close()
    if suggest_new:
        if not exists:
            return True, name
        else:
            # Strip any trailing _<number> so "fit_2" suggests "fit_3", not "fit_2_1"
            base_name = re.sub(r"_\d+$", "", name)
            session = get_session()
            existing_names = session.query(Fit.name).filter(Fit.dataset_id.in_(dataset_ids), Fit.name.startswith(base_name, autoescape=True)).all()
            session.close()
            # Find the largest suffix number among "base_name" and "base_name_<n>"
            pattern = re.compile(rf"^{re.escape(base_name)}(?:_(\d+))?$")
            suffixes = [int(m.group(1) or 0) for (n,) in existing_names if (m := pattern.match(n))]
            next_suffix = max(suffixes, default=0) + 1
            return False, f"{base_name}_{next_suffix}"
    else:
        if not exists:
            return True
        else:
            return False


@callback(
    Output({'type': 'fit-name-input', 'page': MATCH}, 'error'),
    Input({'type': 'fit-name-input', 'page': MATCH}, 'value'),
    Input({'type': 'dataset-dropdown', 'page': MATCH}, 'value'),
)
def validate_fit_name_callback(name, dataset_id):
    """Flag the fit name as an error if a fit with the same name already exists on the selected
    dataset(s). Handles both single-select and multi-select (global/population) dropdowns."""
    if not name or not dataset_id:
        return None
    
    if not validate_fit_name(name, dataset_id):
        return "A fit with this name already exists for the selected dataset(s). Please choose a different name."


@callback(
    Output({"type": "bootstrap-samples", "page": MATCH}, "disabled"),
    Input({"type": "bootstrap-toggle", "page": MATCH}, "checked"),
)
def toggle_bootstrap_samples(checked):
    return not checked


def adv_fit_options_regularisation(page_id):

    return dmc.Accordion(
                    dmc.AccordionItem([
                        dmc.AccordionControl("Advanced Fit Options"),
                        dmc.AccordionPanel([
        dmc.Select(
            label='Regularization Method',
            description="Method for the automatic selection of the optimal regularization parameter:",
            id={"type": "regparam-method", "page": page_id},
            data=regparam_options,
            value='bic',
            clearable=False,
            allowDeselect=False,
        ),
        dmc.Select(
            label = 'Search Method', 
            description="Method for searching the optimal regularization parameter when using automatic selection",
            id={"type": "regparam-search-method", "page": page_id},
            data=[
                {"value": "brent", "label": "Brent Method"},
                {"value": "grid", "label": "Grid Search"},
                {'value': "fixed", "label": "Fixed Value"},
            ],
            value='brent',
            clearable=False,
            allowDeselect=False,
        ),
        dmc.NumberInput(
            label="Fixed Regularization Parameter (α):",
            id={"type": "fixed-alpha", "page": page_id},
            description="Set a fixed regularization parameter (overrides automatic selection)",
            type='text',
            value=0.1,
            step=0.001,
            allowNegative=False,
        ),
        dmc.NumberInput(
            label="Regularization Parameter Search Grid Size:",
            id={"type": "regparam-grid-size", "page": page_id},
            description="Number of points to evaluate when using grid search for automatic regularization parameter selection",
            value=60,
            step=5,
            min=10,
            disabled=True,
        ),

    ],)],value='adv-options'),)

@callback(
        Output({"type": "regparam-grid-size", "page": MATCH}, "disabled"),
        Output({"type": "fixed-alpha", "page": MATCH}, "disabled"),
        Input({"type": "regparam-search-method", "page": MATCH}, "value"),
        prevent_initial_call=False,
    )
def toggle_grid_size(search_method):
    return search_method != 'grid', search_method != 'fixed'

@callback(
    Output({"type": "regparam-search-method", "page": MATCH}, "data"),
    Output({"type": "regparam-search-method", "page": MATCH}, "value"),
    Input({"type": "regparam-method", "page": MATCH}, "value"),
    State({"type": "regparam-search-method", "page": MATCH}, "value"),
    prevent_initial_call=False,
)
def reg_param_search_method_options(criteria,current_search_method):
    if criteria in ['lr','lc']:
        options = [
            {"value": "grid", "label": "Grid Search"},
            {'value': "fixed", "label": "Fixed Value"},
        ]
    else:
        options = [
            {"value": "brent", "label": "Brent Method"},
            {"value": "grid", "label": "Grid Search"},
            {'value': "fixed", "label": "Fixed Value"},
        ]
    if current_search_method not in [opt['value'] for opt in options]:
        new_search_method = options[0]['value']
    else:        
        new_search_method = current_search_method
    return options, new_search_method


def adv_fit_options_parametric(page_id):
    return dmc.Group([
        dmc.NumberInput(label="Maximum Iterations:",
                        id={"type": "max-iter", "page": page_id},
                        value=1000,
                        step=1,
                        min=1,
                        className="mb-2"),
    ],gap="xs",)


def distance_slider(page_id):
    return dmc.InputWrapper(label="Distance Axis (nm):", children=[
        dcc.RangeSlider(
                id= {"type": "distance-axis", "page": page_id},
                min=1.25,
                max=12,
                step=0.25,
                value=[1.75, 6],
                marks={i: f'{i}' for i in range(1, 13)},
                allowCross=False,
                allow_direct_input=True,
                className="dmc"
            )])


def fit_results_tab(page_id):
    """
    Creates the Fit Results tab panel for the fit results tabs. This will display the fit results code after running a fit.
    The panel contains a dmc.CodeHighlight component that will display the fit results as code after running the fit.
    
    Parameters:
    -----------
    page_id: string, the id of the page to use for the fit results code component

    Returns:
    -----------
    tuple: (dmc.TabsTab, dmc.TabsPanel) for the Fit Results tab. 
    The TabsTab will have the label "Fit Results" and the TabsPanel will contain a dmc.CodeHighlight component with id {"type": "fit-results-code", "page": page_id} and default code set to DEFAULT_FIT_RESULTS_CODE.
    """

    tabstab = dmc.TabsTab("Fit Results", value="FitResults")

    panel =  dmc.TabsPanel(value="FitResults", children=[
        dmc.CodeHighlight(
            id={"type": "fit-results-code", "page": page_id},
            code=DEFAULT_FIT_RESULTS_CODE,
            language="plaintext",
            withCopyButton=True,
        )
    ], style={'flex': '1', 'minHeight': 0, 'overflow': 'auto'})
    return tabstab, panel


def goodness_of_fit_tab(page_id):
    """
    Creates the Goodness of Fit tab panel for the fit results tabs. This will display a plot of goodness-of-fit metrics after running a fit.
    The panel contains a dcc.Graph component that will display the goodness-of-fit plot after running the fit.

    Parameters:
    -----------
    page_id: string, the id of the page to use for the goodness-of-fit plot

    Returns:
    -----------
    tuple: (dmc.TabsTab, dmc.TabsPanel) for the Goodness of Fit tab. 
    The TabsTab will have the label "Goodness of Fit" and the TabsPanel will contain a dcc.Graph component with id {"type": "gof-plot", "page": page_id} 
    and default figure set to plotly_goodness_of_fit(). The TabsPanel will have styles set to make it flexible and responsive.
    """

    tabstab = dmc.TabsTab("Goodness of Fit", value="gof")
    panel = dmc.TabsPanel(value="gof", children=[
        dcc.Graph(
            id={"type": "gof-plot", "page": page_id},
            figure=plotly_goodness_of_fit(),
            style={'height': '100%'},
            config={'responsive': True},
        )
    ], style={'flex': '1', 'display': 'flex', 'flexDirection': 'column', 'minHeight': 0})
    return tabstab, panel


def dist_stats_tab(page_id):
    """
    Creates the Distance Statistics tab panel for the fit results tabs. This will display a table of distance distribution statistics after running a fit.
    The panel contains a dmc.Table component that will display the distance distribution statistics after running the fit.  

    Parameters:
    -----------
    page_id: string, the id of the page to use for the distance statistics table

    Returns:
    -----------
    tuple: (dmc.TabsTab, dmc.TabsPanel) for the Distance Statistics tab.
    The TabsTab will have the label "Dist. Stats" and the TabsPanel will contain a dmc.Table component with id {"type": "dist-stats-table", "page": page_id}
    and default data set to a table header with "Statistic", "Value", and "Confidence Interval (95%)". The TabsPanel will have styles set to make it flexible and responsive.

    """

    tabstab = dmc.TabsTab("Dist. Stats", value="dist-stats")

    panel =  dmc.TabsPanel(value="dist-stats", children=[
        dmc.Table(
            id={"type": "dist-stats-table", "page": page_id},
            data={
                "head": ["Statistic", "Value", "Confidence Interval (95%)"],
            },
            striped=True,
            highlightOnHover=True,
        )
    ], style={'flex': '1', 'minHeight': 0, 'overflow': 'auto'})
    return tabstab, panel

def L_curve_tab(page_id):
    tabstab = dmc.TabsTab("L-Curve", value="l-curve")
    panel = dmc.TabsPanel(value="l-curve", children=[
        dcc.Graph(
            id={"type": "l-curve-plot", "page": page_id},
            figure=plotly_lcurve(),
            style={'height': '100%'},
            config={'responsive': True},
        )
    ], style={'flex': '1', 'display': 'flex', 'flexDirection': 'column', 'minHeight': 0})
    return tabstab, panel

def dipolar_spectrum_tab(page_id):
    tabstab = dmc.TabsTab("Dipolar Spectrum", value="dip-spectrum")
    panel = dmc.TabsPanel(value="dip-spectrum", children=[
        dcc.Graph(
            id={"type": "dip-spectrum-plot", "page": page_id},
            figure=plotly_dipolar_spectrum(None),
            style={'height': '100%'},
            config={'responsive': True},
        )
    ], style={'flex': '1', 'display': 'flex', 'flexDirection': 'column', 'minHeight': 0})
    return tabstab, panel

def fit_tab_contents(fit_dict):
    """
    Contents of the result tabs for a stored fit.

    Returns
    -------
    tuple
        The goodness-of-fit figure, the L-curve figure, the data of the distance statistics table and the dipolar
        spectrum figure.
    """
    fit = dl.json_loads(fit_dict['data'])
    dist_stats = {
        "head": ["Statistic", "Value", "Confidence Interval (95%)"],
        "body": [
            [k, f"{v['value']:.3f}", f"[{v['ci'][0]:.3f}, {v['ci'][1]:.3f}]" if v['ci'] else "N/A"]
            for k, v in fit_dict['dist_stats'].items()
        ]
    }
    return plotly_goodness_of_fit(fit), plotly_lcurve(fit), dist_stats, plotly_dipolar_spectrum(fit)


def fit_results_tabs(*tabs):
    """
    Creates a Mantine Paper component containing Tabs for the given tabs. Defaults value to the first tab provided.

    Parameters:
    *tabs: tuples of (dmc.TabsTab, dmc.TabsPanel) to include in the Tabs component
    
    returns:
    dmc.Paper containing the Tabs component with the specified tabs
    """
    tab_tabs = [tabs[i][0] for i in range(len(tabs))]
    tab_panels = [tabs[i][1] for i in range(len(tabs))]
    tab0_value = tabs[0][0].value if len(tabs) > 0 else None

    return dmc.Paper([
                    dmc.Tabs([
                        dmc.TabsList(tab_tabs),
                        *tab_panels
                        ], 
                    style={'flex': '1', 'display': 'flex', 'flexDirection': 'column', 'minHeight': 0}, value=tab0_value)
                    ], variant="outline",
                    style={'flex': '1', 'display': 'flex', 'flexDirection': 'column', 'minHeight': 0, 'overflow': 'hidden'})





def fit_plot(page_id, background_only=False):
    switch_style = {'display': 'none'} if background_only else None
    return dmc.Paper([
        dmc.Group([
            dmc.Text("Dataset:", size="md", id={"type": "fit-plot-dataset-label", "page": page_id}, mb=0),
            dmc.Switch(id={'type': 'fit-plot-showpathways','page':page_id},
                       onLabel="ON", offLabel="OFF",
                       label="Show Pathways", labelPosition='left',
                       size="lg",pr='lg',
                       style=switch_style),
        ],justify="space-between"),
        dcc.Graph(id={"type": "fit-plot", "page": page_id},
                figure=plotly_deerlab(None, background_only=background_only),
                style={'height': '100%'},
                config={'responsive': True})
                ],
                style={'flex': '1', 'display': 'flex', 'flexDirection': 'column', 'minHeight': 300})

@callback(
    Output({'type': 'fit-results-store', 'page': MATCH}, 'data', allow_duplicate=True),
    Input({'type': 'dataset-dropdown', 'page': MATCH}, 'value'),
    prevent_initial_call=True,
)
def plot_dataset(dataset_id):
    if not dataset_id:
        return None
    if not isinstance(dataset_id, list):
        dataset_id = [dataset_id]
    n_datasets = len(dataset_id)
    output = {"fit_type":None}
    
    if n_datasets == 1:
        session = get_session()
        dataset_entry = session.query(Dataset).filter_by(id=dataset_id[0]).first()
        dataset = dataarray_from_database_entry(dataset_entry)
        session.close()
        dataset = dataset.assign_coords(t=dataset.t.values)
        # Normalise the data:
        V = dataset.values.real
        V = V / np.max(V)
        output.update({'t': [dataset.t.values.tolist()], 'V': [V.tolist()]})
        return output
    elif n_datasets > 1:
        session = get_session()
        ts = []
        Vs = []
        for ds_id in dataset_id:
            dataset_entry = session.query(Dataset).filter_by(id=ds_id).first()
            dataset = dataarray_from_database_entry(dataset_entry)
            dataset = dataset.assign_coords(t=dataset.t.values)
            # Normalise the data:
            V = dataset.values.real
            V = V / np.max(V)
            ts.append(dataset.t.values.tolist())
            Vs.append(V.tolist())
        session.close()
        output.update({'t': ts, 'V': Vs})
        return output
    else:
        raise ValueError("Invalid dataset_id: expected a single ID or a list of IDs, got {}".format(dataset_id))

@callback(
    Output({"type": "fit-plot", "page": MATCH}, 'figure'),
    Output({'type': 'fit-plot-showpathways', 'page': MATCH}, 'disabled'),
    Input({'type': 'fit-plot-showpathways', 'page': MATCH}, 'checked'),
    Input({'type': 'fit-results-store', 'page': MATCH}, 'data'),
    prevent_initial_call=True,
)
def toggle_pathways(show_pathways, fit_dict):
    import dash
    outputs_list = dash.callback_context.outputs_list
    page_id = outputs_list[0]['id'].get('page') if outputs_list else None
    background_only = (page_id == 'background')

    if not fit_dict:
        return plotly_deerlab(None, background_only=background_only), True
    if 'data' not in fit_dict:
        return plotly_deerlab(fitresult=fit_dict, background_only=background_only), True
    fit = dl.json_loads(fit_dict['data'])
    if not hasattr(fit, 'pathways') or fit.pathways is None or len(fit.pathways) == 1:
        show_pathways = False
        pathway_option = False
    else:
        pathway_option = True
    return plotly_deerlab(fitresult=fit, showPathways=show_pathways or False, background_only=background_only), not pathway_option


def pathway_input(page_id):
    """
    Pathway selection which follows the experiment type(s) of the dataset(s) in the page's dataset dropdown.

    Also registers the callback that keeps it up to date, so call it once per page, in a static layout. (A shared
    MATCH callback would raise errors on the pages that have a dataset dropdown but no pathway selection.)
    """
    dataset_id = {'type': 'dataset-dropdown', 'page': page_id}
    value_id = {'type': 'pathways-options', 'page': page_id}
    group_id = {'type': 'pathways-options-group', 'page': page_id}
    warning_id = {'type': 'pathways-warning', 'page': page_id}

    @callback(
        Output(group_id, 'children'),
        Output(value_id, 'value'),
        Output(warning_id, 'children'),
        Input(dataset_id, 'value'),
        Input(value_id, 'value'),  # also changed when a queued fit is loaded
    )
    def update(dataset_ids, selected):
        return update_pathways(dataset_ids, selected, dataset_changed=ctx.triggered_id == dataset_id)

    return html.Div([
        dmc.Tooltip(
            dmc.CheckboxGroup(
                id=value_id,
                label="Pathways to include:",
                description="The available pathways depend on the experiment type. Each dataset is fitted with those that exist for its experiment.",
                children=dmc.Group(id=group_id),
                value=['1'], # Default selected pathways
            ),
            label="Select which pathways to include in the fit.",
            position="left", withArrow=True, transitionProps={"duration": 0}, multiline=True, w="15%"),
        html.Div(id=warning_id),
    ])


def update_pathways(dataset_ids, selected, dataset_changed=False):
    """
    Returns the checkboxes, selection and warning of pathway_input for a dataset id, or list of ids.

    Pathways that none of the experiments have are deselected, as they have no checkbox. Recommended pathways are
    selected only if dataset_changed, so that the user can deselect them, which gives a warning.
    """
    session = get_session()
    ids = dataset_ids if isinstance(dataset_ids, list) else [dataset_ids]
    exps = {exp for (exp,) in session.query(Dataset.exp).filter(Dataset.id.in_(ids))}
    session.close()
    options = [e for e in experiment_type_options if e['value'] in exps]
    n_pathways = max((e['max_pathways'] for e in options), default=DEFAULT_MAX_PATHWAYS)

    value = [p for p in selected or [] if int(p) <= n_pathways]
    if selected and not value:
        value = ['1']
    messages = []
    for e in options:
        missing = [str(p) for p in e.get('recommended_pathways', []) if str(p) not in value]
        if dataset_changed:
            value += missing
        elif missing:
            messages.append(f"Pathway {', '.join(missing)} is not selected. It should normally be included for {e['label']}.")

    checkboxes = [dmc.Checkbox(value=str(i), label=str(i)) for i in range(1, n_pathways + 1)]
    warning = dmc.Alert(" ".join(messages), color="yellow", mt="xs", p="xs",
                        icon=DashIconify(icon='mdi:alert-circle-outline')) if messages else None
    return checkboxes, no_update if value == selected else value, warning


@callback(
    Output({"type": "fit-dl-modal",'page': MATCH}, "opened", allow_duplicate=True),
    Output({"type": "fit-dl-store",'page': MATCH}, "data", allow_duplicate=True),
    Input({"type":'download-fit-btn','page': MATCH}, 'n_clicks'),
    State({'type':'fit-results-store','page': MATCH}, 'data'),
    prevent_initial_call=True
)
def download_fit(n_clicks, fit_store):
    if n_clicks is None or not fit_store:
        return False, no_update
    
    return True, fit_store


# ---------------------------------------------------------------------------
# Overview Tab Components, Cards and Callbacks
# ---------------------------------------------------------------------------


METRIC_CONFIG = {
    "mnr":       {"title": "MNR",  "description": "Modulation Noise Ratio",           "thresholds": {"direction": "higher_better", "good": 50,   "moderate": 20}},
    "chi2":      {"title": "Chi²", "description": "Reduced Chi-squared",         "thresholds": {"direction": "lower_better",  "good": 1.5,  "moderate": 3}},
    "rmsd":      {"title": "RMSD", "description": "Root Mean Square Deviation",  "thresholds": {"direction": "lower_better",  "good": 0.01, "moderate": 0.02}},
    "lambda":    {"title": "λ",    "description": "Modulation Depth",            "thresholds": None},
    "mean_dist": {"title": "⟨r⟩",  "description": "Mean Distance (nm)",          "thresholds": None},
    "std_dist":  {"title": "σᵣ",   "description": "Std. Deviation (nm)",         "thresholds": None},
}


def _make_card_children(title, value, uncertainty=None, description=None, thresholds=None):
    """Builds the dmc.Stack children for an overview card. Used by overview_card and the update callback."""
    color = "gray"
    if value is not None and thresholds is not None:
        direction = thresholds.get("direction", "lower_better")
        good = thresholds.get("good")
        moderate = thresholds.get("moderate")
        if direction == "higher_better":
            color = "green" if value > good else "orange" if value > moderate else "red"
        else:
            color = "green" if value < good else "orange" if value < moderate else "red"

    value_str = "N/A" if value is None else f"{value:.4g}" if isinstance(value, float) else str(value)

    children = [
        dmc.Text(title, size="lg", fw=700),
        dmc.Text(value_str, size="xl", fw=700, c=color),
    ]
    if uncertainty is not None:
        unc_str = f"± {uncertainty:.4g}" if isinstance(uncertainty, float) else f"± {uncertainty}"
        children.append(dmc.Text(unc_str, size="sm", c="dimmed"))
    if description is not None:
        children.append(dmc.Text(description, size="xs", c="dimmed"))

    return dmc.Stack(children, gap=2, align="center")


def overview_card(metric_id, page_id, value=None, uncertainty=None):
    """
    Creates a rectangular card component for displaying a fit metric.

    Parameters:
    -----------
    metric_id: string key from METRIC_CONFIG (e.g. "mnr", "chi2")
    page_id: string, the id of the parent page — included in the component id for pattern-matching callbacks
    value: numeric or None; None renders "N/A"
    uncertainty: numeric or None; if provided shown as "± uncertainty"

    Returns:
    -----------
    dmc.Paper with id {"type": "overview-card", "metric": metric_id, "page": page_id}
    """
    config = METRIC_CONFIG.get(metric_id, {"title": metric_id, "description": None, "thresholds": None})
    return dmc.Paper(
        _make_card_children(config["title"], value, uncertainty, config["description"], config["thresholds"]),
        id={"type": "overview-card", "metric": metric_id, "page": page_id},
        withBorder=True,
        p="md",
        style={"textAlign": "center", "minWidth": 120},
    )





def overview_tab(page_id):
    """
    Creates an overview tab panel for the fit_results. This will display a number of key metrics about the fit in a simple format.
    The key metrics are displayed as a number of cards created by the function overview_card.
    The MNR, and chi2 and RMSD cards, change colour based on the value of the metric, with thresholds for good, moderate, and poor fit quality. 
    The thresholds are defined in the function overview_card.
    
    Displayed Cards:
    - MNR: Modulation Noise Ratio, with thresholds for good (>50), moderate (20-50), and poor (<20) fit quality
    - Chi2: reduced Chi-squared statistic, with thresholds for good (<1.5), moderate (1.5-3), and poor (>3) fit quality
    - RMSD: Root Mean Square Deviation, with thresholds for good (<0.05), moderate (0.05-0.1), and poor (>0.1) fit quality
    - Modulation Depth, lambda: no specific thresholds, just displays the value and uncertainty if available

    - The cards are arranged in a responsive grid layout that adjusts based on the screen size, with a gap between the cards.

        Returns:
    -----------
    tuple: (dmc.TabsTab, dmc.TabsPanel) for the overview tab.


    """
    tabstab = dmc.TabsTab("Overview", value="overview")
    panel = dmc.TabsPanel(value="overview", children=[
        # Dummy components so the shared overview-card callback can find all its MATCH inputs
        dcc.Store(id={"type": "fit-results-store-multi", "page": page_id}),
        html.Div(dmc.Pagination(id={"type": "fit-plot-pagination", "page": page_id}, total=1, value=1), style={"display": "none"}),
        *_overview_card_grids(page_id),
    ], style={'flex': '1', 'display': 'flex', 'flexDirection': 'column', 'minHeight': 0})
    return tabstab, panel


def overview_tab_global(page_id, n_datasets=1):
    """
    Creates an overview tab panel for globally fitted datasets, where each dataset's
    metrics are displayed on a separate page navigated by a dmc.Pagination component.
    The layout is identical to overview_tab but repeated over multiple pages.

    A dcc.Store with id {"type": "overview-global-data-store", "page": page_id} holds
    the metric data for all datasets as a list of dicts (one per dataset). A callback
    should update the cards when the pagination value changes.

    Parameters:
    -----------
    page_id: string, the id of the page
    n_datasets: int, the initial number of pages (datasets); defaults to 1

    Returns:
    -----------
    tuple: (dmc.TabsTab, dmc.TabsPanel) for the overview tab.
    """
    tabstab = dmc.TabsTab("Overview", value="overview")
    panel = dmc.TabsPanel(value="overview", children=[
        dcc.Store(id={"type": "overview-global-data-store", "page": page_id}, data=[]),
        dmc.Stack([
            *_overview_card_grids(page_id),
            dmc.Center(
                dmc.Pagination(
                    id={"type": "overview-pagination", "page": page_id},
                    total=n_datasets,
                    value=1,
                    withEdges=True,
                ),
                mb="md",
            ),
        ], gap="md")
    ], style={'flex': '1', 'display': 'flex', 'flexDirection': 'column', 'minHeight': 0})
    return tabstab, panel


def _overview_card_grids(page_id):
    """Returns the two SimpleGrid rows of overview cards (shared between overview_tab and overview_tab_global)."""
    return [
        dmc.SimpleGrid(
            cols={"base": 1, "sm": 3, "lg": 4},
            mt="md",
            spacing="md",
            children=[
                overview_card("mnr",    page_id),
                overview_card("lambda", page_id),
                overview_card("chi2",   page_id),
                overview_card("rmsd",   page_id),
                overview_card("mean_dist", page_id),
                overview_card("std_dist",  page_id),
                number_of_warnings_card(None, None, page_id),
            ],
        ),
        # dmc.SimpleGrid(
        #     cols={"base": 1, "sm": 2, "lg": 4},
        #     mb="md",
        #     spacing="md",
        #     children=[
        #         

        #     ],
        # ),
    ]


# ---------------------------------------------------------------------------
# Overview card callbacks — registered once, work for every page via MATCH
# ---------------------------------------------------------------------------

def _extract_overview_metrics(store_data,page_number=None):
    """
    Extracts overview card metrics from a fit-results-store dict.

    Reads from:
    - store_data['gof']        → MNR, chi2red (chi²), RMSD, lam (λ)
    - store_data['dist_stats'] → mean (⟨r⟩), std (σᵣ) with confidence intervals

    Returns a dict keyed by metric_id matching METRIC_CONFIG.
    """
    if not store_data:
        return {}

    if isinstance(store_data, list):
        store_data = store_data[page_number] if page_number is not None else store_data[0]

    gof = store_data.get('gof') or {}
    dist_stats = store_data.get('dist_stats') or {}
    if page_number is not None:
        if isinstance(gof, list):
            gof = gof[page_number] if page_number < len(gof) else {}
        if isinstance(dist_stats, list):
            dist_stats = dist_stats[page_number] if page_number < len(dist_stats) else {}

    def _gof(key, *aliases):
        for k in (key,) + aliases:
            v = gof.get(k)
            if v is not None:
                return float(v)
        return None

    def _dist(key):
        entry = dist_stats.get(key) or {}
        val = entry.get('value')
        ci = entry.get('ci')
        unc = (ci[1] - ci[0]) / 2 if ci else None
        return (float(val) if val is not None else None), (float(unc) if unc is not None else None)

    mean_val, mean_unc = _dist('mean')
    std_val, std_unc = _dist('std')

    stored_warnings = store_data.get('warnings')
    if stored_warnings is None:
        warning_counts = {'critical': None, 'moderate': None}
    else:
        warning_counts = count_by_level(warnings_from_dict(stored_warnings))

    return {
        'warnings':  warning_counts,
        'mnr':       {'value': _gof('MNR', 'mnr'),           'uncertainty': None},
        'chi2':      {'value': _gof('chi2red', 'chi2'),       'uncertainty': None},
        'rmsd':      {'value': _gof('RMSD', 'rmsd'),          'uncertainty': None},
        'lambda':    {'value': _gof('lam', 'lambda', 'LAM'),  'uncertainty': None},
        'mean_dist': {'value': mean_val,                       'uncertainty': mean_unc},
        'std_dist':  {'value': std_val,                        'uncertainty': std_unc},
    }


def _render_cards(outputs, metrics):
    """Renders card children for each output id using a metrics dict from _extract_overview_metrics."""
    result = []
    for out in outputs:
        metric = out["id"]["metric"]
        if metric == "warnings":
            counts = metrics.get("warnings") or {}
            result.append(number_of_warnings_children(
                counts.get("critical"), counts.get("moderate"), out["id"]["page"]))
            continue
        config = METRIC_CONFIG.get(metric, {"title": metric, "description": None, "thresholds": None})
        metric_data = metrics.get(metric, {})
        result.append(_make_card_children(
            title=config["title"],
            value=metric_data.get("value"),
            uncertainty=metric_data.get("uncertainty"),
            description=config["description"],
            thresholds=config["thresholds"],
        ))
    return result




@callback(
    Output({"type": "overview-card", "metric": ALL, "page": MATCH}, "children"),
    Input({"type": "fit-results-store", "page": MATCH}, "data"),
    Input({"type": "fit-results-store-multi", "page": MATCH}, "data"),
    Input({"type": "fit-plot-pagination", "page": MATCH}, "value"),
    prevent_initial_call=True,
)
def update_overview_cards(store_data, store_data_multi, page_number=None):
    """Updates all overview cards on a page whenever fit-results-store changes."""
    import dash
    outputs = dash.callback_context.outputs_list
    if store_data_multi is not None:
        page_idx = (page_number or 1) - 1
        return _render_cards(outputs, _extract_overview_metrics(store_data_multi, page_idx))
    return _render_cards(outputs, _extract_overview_metrics(store_data))

