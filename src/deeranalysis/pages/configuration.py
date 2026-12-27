import dash
from dash import html, dcc, callback, Input, Output, State, MATCH, clientside_callback
import dash_bootstrap_components as dbc
import dash_mantine_components as dmc
from dash_iconify import DashIconify
from importlib.metadata import version as get_version
import sys
from deeranalysis.utils.logs_plugin import get_logs_api_db, set_logs_api_key
from deeranalysis.utils.database import (
    get_appearance_settings, save_appearance_settings, get_job_settings, save_job_settings,
    compact_db, get_database_usage, get_session, get_distance_axes, get_link_pathways, save_fit_settings, reset_settings,
    CPU_CORES, DEFAULT_DISTANCE_AXES, DEFAULT_MAX_WORKERS, DEFAULT_MAX_CACHED_JOBS,
)
from deeranalysis.utils.job_tracking import count_running_jobs, prune_unsaved_jobs
from deerlab import show_config
dash.register_page(__name__, path='/config')
page_id= 'config'


try:
    _current_version = get_version("DeerAnalysis")
except Exception:
    _current_version = "unknown"

try:
    _current_python_version = ".".join(map(str, sys.version_info[:3]))
except Exception:
    _current_python_version = "unknown"

try:
    _current_deerlab_version = get_version("deerlab")
except Exception:
    _current_deerlab_version = "unknown"



def distance_axis_id(fit, field):
    return {"type": "config-distance-axis", "fit": fit, "field": field}


DISTANCE_AXIS_IDS = [distance_axis_id(fit, field) for fit, axis in DEFAULT_DISTANCE_AXES.items() for field in axis]


def distance_axis_input(fit, label, description):
    """Choice between a fixed step and a fixed number of points for the distance axis of a kind of fit."""
    default = DEFAULT_DISTANCE_AXES[fit]
    return dmc.Stack([
        dmc.Text(label, size="sm", fw=500),
        dmc.Text(description, size="xs", c="dimmed"),
        dmc.Group([
            dmc.SegmentedControl(id=distance_axis_id(fit, "mode"), value=default["mode"], size="sm", data=[
                {"value": "step", "label": "Fixed step"}, {"value": "points", "label": "Fixed number of points"}]),
            dmc.NumberInput(id=distance_axis_id(fit, "step"), value=default["step"], min=0.01, max=0.5, step=0.005,
                            decimalScale=3, suffix=" nm", clampBehavior="strict", w=140),
            dmc.NumberInput(id=distance_axis_id(fit, "points"), value=default["points"], min=20, max=1000, step=10,
                            allowDecimal=False, suffix=" points", w=140),
        ], mt="xs"),
    ], gap=0, mb="sm")


#: Label and colour of the parts of the database, see `get_database_usage`
DATABASE_PARTS = {
    "saved": ("Saved fits and datasets", "brand"),
    "jobs": ("Results in the job list", "warning"),
    "deleted": ("Empty (deleted items)", "gray"),
}


def format_size(size):
    return f"{size/1e9:.2f} GB" if size >= 1e9 else f"{size/1e6:.1f} MB"


def database_usage():
    """Bar and list of what takes up the space in the database."""
    usage = get_database_usage()
    return dmc.Stack([
        dmc.Group([dmc.Text("Database size", size="sm", fw=500), dmc.Text(format_size(usage["total"]), size="sm")]),
        dmc.ProgressRoot([dmc.ProgressSection(value=100*usage[part]/usage["total"], color=color)
                          for part, (_, color) in DATABASE_PARTS.items()], size="lg"),
        *[dmc.Group([dmc.Badge(color=color, variant="filled", circle=True, size="xs"),
                     dmc.Text(label, size="sm", w=220, c="dimmed"), dmc.Text(format_size(usage[part]), size="sm")],
                    gap="xs") for part, (label, color) in DATABASE_PARTS.items()],
        dmc.Text("Empty space is reused for new fits. Compact the database to make the file smaller.",
                 size="xs", c="dimmed"),
    ], gap="xs")


layout = dmc.Container([
    dmc.Title("Configuration", order=1, mb="md"),
    dmc.Divider(mb="lg"),
    
    dmc.Accordion(
        multiple=True,
        value=["about","general","database","jobs","deerlab-fits"],
        children=[
            # About / Version
            dmc.AccordionItem(
                value="about",
                children=[
                    dmc.AccordionControl(
                        "About",
                        icon=DashIconify(icon="mdi:information-outline", width=20),
                    ),
                    dmc.AccordionPanel([
                        dmc.Stack([
                            dmc.Group([
                                dmc.Text("Installed version", size="sm", w=160, c="dimmed"),
                                dmc.Badge(_current_version, color="brand", variant="light"),
                            ], gap="xs"),
                            dmc.Group([
                                dmc.Text("Latest version", size="sm", w=160, c="dimmed"),
                                dmc.Badge(
                                    id="config-latest-version-badge",
                                    children="Checking...",
                                    color="gray",
                                    variant="light",
                                ),
                                dmc.Badge(
                                    id="config-version-status-badge",
                                    children="",
                                    variant="dot",
                                    style={"display": "none"},
                                ),
                            ], gap="xs"),
                            dmc.Group([
                                dmc.Text("Python version", size="sm", w=160, c="dimmed"),
                                dmc.Badge(_current_python_version, color="brand", variant="light"),
                            ], gap="xs"),
                            dmc.Group([
                                dmc.Text("DeerLab version", size="sm", w=160, c="dimmed"),
                                dmc.Badge(_current_deerlab_version, color="brand", variant="light"),
                            ], gap="xs"),
                        ], gap="sm"),
                    ]),
                ],
            ),

            # General Settings
            dmc.AccordionItem(
                value="general",
                children=[
                    dmc.AccordionControl(
                        "General Settings",
                        icon=DashIconify(icon="mdi:cog", width=20)
                    ),
                    dmc.AccordionPanel([
                        dmc.Stack([
                            dmc.Switch(
                                id="config-dark-mode",
                                label="Dark Mode",
                                description="Enable dark mode theme",
                                size="sm",
                                mb="sm",
                                onLabel=DashIconify(icon="tabler:moon", width=16),
                                offLabel=DashIconify(icon="tabler:sun", width=16),
                            ),
                            dmc.Stack([
                                dmc.Text("UI Scale", size="sm", fw=500),
                                dmc.Text("Adjust the size of all interface elements", size="xs", c="dimmed"),
                                dmc.Slider(
                                    id="config-ui-scale",
                                    value=1.0,
                                    min=0.75,
                                    max=1.5,
                                    step=0.05,
                                    marks=[
                                        {"value": 0.75, "label": "XS"},
                                        {"value": 1.0, "label": "Normal"},
                                        {"value": 1.25, "label": "Large"},
                                        {"value": 1.5, "label": "XL"},
                                    ],
                                    mt="xs",
                                    mb="xl",
                                ),
                            ], gap=0, mb="sm"),
                                                        dmc.Switch(
                                id="config-auto-save-fits",
                                label="Auto-save fits",
                                description="Save each fit to the database as soon as its job finishes. "
                                            "When off, results stay in the job list until you save them.",
                                checked=True,
                                size="sm",
                                mb="sm",
                            ),
                            dmc.NumberInput(
                                id="config-max-cached-jobs",
                                label="Maximum unsaved jobs",
                                description="How many finished but unsaved job results to keep. "
                                            "Older unsaved results are discarded.",
                                value=DEFAULT_MAX_CACHED_JOBS,
                                min=1,
                                max=50,
                                step=1,
                                allowDecimal=False,
                                w="90%",
                                mb="sm",
                            ),
                            dmc.Stack([
                                dmc.Text("CPU cores", size="sm", fw=500),
                                dmc.Text("How many cores to use for running fits in parallel, in AutoFit and for "
                                         "bootstrapping. More is faster, but needs more memory and can slow down "
                                         "other programs.", size="xs", c="dimmed"),
                                dmc.Slider(
                                    id="config-max-workers",
                                    value=DEFAULT_MAX_WORKERS,
                                    min=1,
                                    max=CPU_CORES,
                                    step=1,
                                    marks=[{"value": n, "label": str(n)}
                                           for n in sorted({1, DEFAULT_MAX_WORKERS, CPU_CORES})],
                                    mt="xs",
                                    mb="xl",
                                ),
                            ], gap=0, mb="sm"),
                            dmc.Select(
                                id="config-plot-theme",
                                label="Plot Theme",
                                description="Default theme for plotly figures (Auto follows dark/light mode)",
                                data=[
                                    {"value": "auto", "label": "Auto (follows dark mode)"},
                                    {"value": "plotly", "label": "Plotly"},
                                    {"value": "plotly_white", "label": "Plotly White"},
                                    {"value": "plotly_dark", "label": "Plotly Dark"},
                                    {"value": "ggplot2", "label": "ggplot2"},
                                    {"value": "seaborn", "label": "Seaborn"},
                                ],
                                value="auto",
                                mb="sm"
                            ),
                            dmc.Button(
                                id='db-reset-btn',
                                color='danger',
                                variant='outline',
                                leftSection=DashIconify(icon="mdi:database-remove", width=20),
                                children="Reset Database",
                                mt="md"
                            ),
                            dmc.Modal(
                                id="db-reset-modal",
                                title="Confirm Database Reset",
                                centered=True,
                                children=[
                                    html.P("Are you sure you want to reset the database? This will delete all stored datasets, fits, and results. This action cannot be undone."),
                                    dmc.Group([
                                        dmc.Button("Cancel", id="db-reset-cancel-btn", color="gray", variant="outline"),
                                        dmc.Button("Confirm Reset", id="db-reset-confirm-btn", color="danger")
                                    ], justify="flex-end", mt="md")
                                ]
                            )
                        ])
                    ])
                ]
            ),
            

            dmc.AccordionItem(
                value="database",
                children=[
                    dmc.AccordionControl("Database", icon=DashIconify(icon="mdi:database", width=20)),
                    dmc.AccordionPanel([
                        html.Div(id="config-database-usage"),
                        dmc.Button("Compact database", id="config-compact-btn", variant="outline", mt="sm",
                                   leftSection=DashIconify(icon="mdi:archive-arrow-down-outline", width=20)),
                    ]),
                ],
            ),

            # # DeerLab Settings
            # dmc.AccordionItem(
            #     value="deerlab",
            #     children=[
            #         dmc.AccordionControl(
            #             "DeerLab Settings",
            #             icon=DashIconify(icon="mdi:chart-bell-curve", width=20)
            #         ),
            #         dmc.AccordionPanel([
            #             dmc.Stack([
            #                 dmc.NumberInput(
            #                     id="config-dl-max-iterations",
            #                     label="Maximum Iterations",
            #                     description="Maximum number of iterations for fitting algorithms",
            #                     value=10000,
            #                     min=100,
            #                     max=1000000,
            #                     step=1000,
            #                     mb="sm",
            #                     allowDecimal=False
            #                 ),
            #                 dmc.NumberInput(
            #                     id="config-dl-tolerance",
            #                     label="Convergence Tolerance",
            #                     description="Tolerance for convergence criteria",
            #                     value=1e-6,
            #                     min=1e-10,
            #                     max=1e-3,
            #                     step=1e-7,
            #                     decimalScale=10,
            #                     mb="sm"
            #                 ),
            #                 dmc.Select(
            #                     id="config-dl-regparam-method",
            #                     label="Default Regularization Parameter Method",
            #                     description="Method for selecting regularization parameter",
            #                     data=[
            #                         {"value": "aic", "label": "AIC (Akaike Information Criterion)"},
            #                         {"value": "bic", "label": "BIC (Bayesian Information Criterion)"},
            #                         {"value": "cv", "label": "Cross-Validation"},
            #                         {"value": "gcv", "label": "Generalized Cross-Validation"},
            #                     ],
            #                     value="bic",
            #                     mb="sm"
            #                 ),
            #                 dmc.Select(
            #                     id='config-dl-nnls-backend',
            #                     label='Default NNLS Backend',
            #                     description='Default solver used to solve a non-negative least-squares problem',
            #                     data=[
            #                         {'value': 'qp', 'label': 'quadprog'},
            #                         {'value': 'cvx', 'label': 'cvxopt'},
            #                         {'value': 'fnnls', 'label': 'fast NNLS'},
            #                     ],
            #                     value='qp',
            #                     mb='sm'     
            #                 ),
            #                 dmc.NumberInput(
            #                     id="config-dl-bootstrap-samples",
            #                     label="Default Bootstrap Samples",
            #                     description="Number of bootstrap samples for uncertainty analysis",
            #                     value=50,
            #                     min=10,
            #                     max=1000,
            #                     step=10,
            #                     allowDecimal=False,
            #                     mb="sm"
            #                 ),
            #             ])
            #         ])
            #     ]
            # ),
            
            dmc.AccordionItem(
                value="deerlab-fits",
                children=[
                    dmc.AccordionControl("DeerLab Fits", icon=DashIconify(icon="mdi:chart-bell-curve", width=20)),
                    dmc.AccordionPanel([
                        distance_axis_input("single", "Distance axis of single-dataset fits",
                                            "For AutoFit, non-parametric and parametric fits. Smaller steps fit narrow "
                                            "distributions better."),
                        distance_axis_input("global", "Distance axis of global and population fits",
                                            "Many points can make global fits very slow, especially for wide distance "
                                            "ranges."),
                        dmc.Switch(
                            id="config-link-pathways",
                            label="Link pathways 2 and 3",
                            description="Fit a single amplitude (lam23) for pathways 2 and 3 when both are selected, as "
                                        "they are equally likely. For 4-pulse and 5-pulse DEER, RIDME and DQC. AutoFit "
                                        "always links them.",
                            checked=True,
                            size="sm",
                            mb="sm",
                        ),
                    ]),
                ],
            ),

            # DeerNet Settings
            dmc.AccordionItem(
                value="deernet",
                children=[
                    dmc.AccordionControl(
                        "DeerNet Settings",
                        icon=DashIconify(icon="mdi:brain", width=20)
                    ),
                    dmc.AccordionPanel([
                        dmc.Stack([
                            dmc.Button(
                                "Download/Re-Download Models",
                                id = 'dn-model-download',
                                 variant="outline"
                            ),
                            dmc.Select(
                                id="config-dn-default-model-size",
                                label="Default Model Size",
                                description="Default neural network model size",
                                data=[
                                    {"value": "128", "label": "128"},
                                    {"value": "256", "label": "256"},
                                    {"value": "512", "label": "512"},
                                ],
                                value="512",
                                mb="sm"
                            ),
                            # dmc.Select(
                            #     id="config-dn-uncertainty-type",
                            #     label="Default Uncertainty Type",
                            #     description="Default method for uncertainty quantification",
                            #     data=[
                            #         {"value": "net", "label": "Network Ensemble"},
                            #         {"value": "boot", "label": "Bootstrap"},
                            #     ],
                            #     value="net",
                            #     mb="sm"
                            # ),
                            # dmc.NumberInput(
                            #     id="config-dn-ensemble-size",
                            #     label="Ensemble Size",
                            #     description="Number of networks in ensemble for uncertainty",
                            #     value=10,
                            #     min=5,
                            #     max=50,
                            #     step=5,
                            #     mb="sm"
                            # ),
                            # dmc.Switch(
                            #     id="config-dn-gpu-acceleration",
                            #     label="GPU Acceleration",
                            #     description="Use GPU for DeerNet inference (if available)",
                            #     checked=False,
                            #     size="md",
                            #     mb="sm"
                            # ),
                            # dmc.TextInput(
                            #     id="config-dn-model-path",
                            #     label="Custom Model Path",
                            #     description="Path to custom DeerNet models (optional)",
                            #     placeholder="/path/to/models",
                            #     mb="sm"
                            # ),
                        ])
                    ])
                ]
            ),
            
            # LogsPlugin Settings
            dmc.AccordionItem(
                value="logsplugin",
                children=[
                    dmc.AccordionControl(
                        "LogsPlugin Settings",
                        icon=DashIconify(icon="mdi:file-document-outline", width=20)
                    ),
                    dmc.AccordionPanel([
                        dmc.Stack([
                            dmc.TextInput(
                                id="config-logs-api-url",
                                label="Logs API URL",
                                description="URL for the logs API endpoint",
                                placeholder="https://api.example.com/logs",
                                mb="sm"
                            ),
                            dmc.PasswordInput(
                                id="config-logs-api-key",
                                label="Logs API Key",
                                description="API key for authentication",
                                placeholder="Enter your API key",
                                mb="sm"
                            ),
                        ])
                    ])
                ]
            ),
        ],
    ),
    
    dmc.Space(h="xl"),
    
    dmc.Group([
        dmc.Button(
            "Save Configuration",
            id="config-save-btn",
            leftSection=DashIconify(icon="mdi:content-save", width=20),
            color="brand",
        ),
        dmc.Button(
            "Reset to Defaults",
            id="config-reset-btn",
            leftSection=DashIconify(icon="mdi:restore", width=20),
            variant="outline",
            color="gray",
        ),
    ]),
    
    dmc.Space(h="md"),

    dcc.Store(id="config-reset-store"),  # changes after a reset, to reload the settings shown

    dmc.Modal(
        id="config-reset-modal",
        title="Confirm Reset",
        centered=True,
        children=[
            html.P("Are you sure you want to reset all settings to their default values? Your logs API login, datasets and fits are kept. This action cannot be undone."),
            dmc.Group([
                dmc.Button("Cancel", id="config-reset-cancel-btn", color="gray", variant="outline"),
                dmc.Button("Confirm Reset", id="config-reset-confirm-btn", color="danger")
            ], justify="flex-end", mt="md")
        ]
    ),
    
    dmc.Notification(
        id="config-notification",
        title="",
        message="",
        action="hide",
    ),
    
], size="lg", py="md")

clientside_callback(
        """
        function updateLoadingState(n_clicks) {
            return true
        }
        """,
        Output("dn-model-download", "loading", allow_duplicate=True),
        Input("dn-model-download", "n_clicks"),
        prevent_initial_call=True,
    )


# Callbacks for saving and resetting configuration
@callback(
    Output("config-notification", "action"),
    Output("config-notification", "title"),
    Output("config-notification", "message"),
    Output("config-notification", "color"),
    Output("color-scheme-store", "data", allow_duplicate=True),
    Output("ui-scale-store", "data", allow_duplicate=True),
    Output("plot-theme-store", "data", allow_duplicate=True),
    Input("config-save-btn", "n_clicks"),
    State("config-dark-mode", "checked"),
    State("config-ui-scale", "value"),
    # State("config-default-path", "value"),
    State("config-plot-theme", "value"),
    State("config-logs-api-url", "value"),
    State("config-logs-api-key", "value"),
    State("config-auto-save-fits", "checked"),
    State("config-max-cached-jobs", "value"),
    State("config-max-workers", "value"),
    State("config-link-pathways", "checked"),
    *[State(i, "value") for i in DISTANCE_AXIS_IDS],
    prevent_initial_call=True
)
def save_configuration(n_clicks, dark_mode, ui_scale, plot_theme, logs_url, logs_api_key,
                       auto_save_fits, max_cached_jobs, max_workers, link_pathways, *distance_axes):
    if n_clicks:
        try:
            if logs_url and logs_api_key:
                set_logs_api_key(logs_url, logs_api_key)
            color_scheme = "dark" if dark_mode else "light"
            scale = ui_scale if ui_scale is not None else 1.0
            theme = plot_theme or "auto"
            save_appearance_settings(color_scheme, scale, theme)
            max_cached = int(max_cached_jobs) if max_cached_jobs else DEFAULT_MAX_CACHED_JOBS
            save_job_settings(bool(auto_save_fits), max_cached, max_workers)
            axes = {fit: dict(axis) for fit, axis in DEFAULT_DISTANCE_AXES.items()}
            for i, value in zip(DISTANCE_AXIS_IDS, distance_axes):
                axes[i["fit"]][i["field"]] = value or axes[i["fit"]][i["field"]]
            save_fit_settings(axes, bool(link_pathways))
            prune_unsaved_jobs(max_cached)
            return "show", "Success", "Configuration saved successfully", "success", color_scheme, scale, theme
        except Exception as e:
            return "show", "Error", f"Failed to save configuration: {str(e)}", "danger", dash.no_update, dash.no_update, dash.no_update
    return "hide", "", "", "brand", dash.no_update, dash.no_update, dash.no_update


@callback(
    Output("config-dark-mode", "checked"),
    Output("config-ui-scale", "value"),
    Output("config-plot-theme", "value"),
    Input("config-dark-mode", "id"),
    Input("config-reset-store", "data"),
)
def load_appearance_on_page_load(*_):
    color_scheme, scale, plot_theme = get_appearance_settings()
    return color_scheme == "dark", scale, plot_theme or "auto"


@callback(
    Output("config-auto-save-fits", "checked"),
    Output("config-max-cached-jobs", "value"),
    Output("config-max-workers", "value"),
    Input("config-auto-save-fits", "id"),
    Input("config-reset-store", "data"),
)
def load_job_settings_on_page_load(*_):
    return get_job_settings()


@callback(
    Output("config-database-usage", "children"),
    Input("config-notification", "action"),  # Saving can discard job results
    Input("db-reset-modal", "opened"),
)
def show_database_usage(*_):
    return database_usage() if get_session() else dash.no_update


@callback(
    Output("config-notification", "action", allow_duplicate=True),
    Output("config-notification", "title", allow_duplicate=True),
    Output("config-notification", "message", allow_duplicate=True),
    Output("config-notification", "color", allow_duplicate=True),
    Input("config-compact-btn", "n_clicks"),
    running=[(Output("config-compact-btn", "loading"), True, False)],
    prevent_initial_call=True,
)
def compact_database(n_clicks):
    if not n_clicks:
        return [dash.no_update] * 4
    if count_running_jobs():
        return "show", "Jobs running", "Wait until all jobs have finished before compacting the database.", "warning"
    before = get_database_usage()["total"]
    try:
        compact_db()
    except Exception as e:
        return "show", "Error", f"Failed to compact the database: {e}", "danger"
    return ("show", "Success",
            f"Database compacted from {format_size(before)} to {format_size(get_database_usage()['total'])}", "success")


@callback(
    Output("config-link-pathways", "checked"),
    *[Output(i, "value") for i in DISTANCE_AXIS_IDS],
    Input("config-save-btn", "id"),
    Input("config-reset-store", "data"),
)
def load_fit_settings_on_page_load(*_):
    axes = get_distance_axes()
    return [get_link_pathways(), *(axes[i["fit"]][i["field"]] for i in DISTANCE_AXIS_IDS)]


@callback(
    Output(distance_axis_id(MATCH, "step"), "style"),
    Output(distance_axis_id(MATCH, "points"), "style"),
    Input(distance_axis_id(MATCH, "mode"), "value"),
)
def show_distance_axis_value(mode):
    return [{} if mode == field else {"display": "none"} for field in ("step", "points")]


@callback(
    Output("config-reset-modal", "opened", allow_duplicate=True),
    Input("config-reset-btn", "n_clicks"),
    prevent_initial_call=True
)
def reset_configuration(n_clicks):
    if (n_clicks):
        # This callback now just triggers the modal
        return True if n_clicks else False
    return False


# Trigger callback on page load and after save to keep values updated
@callback(
    Output("config-logs-api-url", "value"),
    Output("config-logs-api-key", "value"),
    Input("config-logs-api-url", "id"),
    Input("config-notification", "action"),  # Refresh after save
    prevent_initial_call=False
)
def load_logs_values_on_page_load(_, notification_action):
    """Load LOGS API credentials from database"""
    url, apiKey = get_logs_api_db()
    return url or "", apiKey or ""

###############################################################################
# Callbacks for downloading DeerNet model
###############################################################################
@callback(
        Output("dn-model-download", "leftSection"),
        Output("dn-model-download", "variant"),
        Output("dn-model-download", "loading"),
        Input("dn-model-download","n_clicks"),
        prevent_initial_call=True
)
def download_deernet_models(n_clicks):
    from deeranalysis.components.setup_modal_desktop import download_deernet_models
    if n_clicks:
        download_deernet_models()
        return DashIconify(icon="tabler:check", color="var(--mantine-color-success-text)"), "filled", False
    return dash.no_update


###############################################################################
# Callbacks for handling database reset confirmation
###############################################################################

@callback(
    Output("config-reset-modal", "opened", allow_duplicate=True),
    Input("config-reset-cancel-btn", "n_clicks"),
    prevent_initial_call=True
)
def close_reset_modal(_):
    return False


@callback(
    Output("config-reset-modal", "opened", allow_duplicate=True),
    Output("config-reset-store", "data"),
    Output("config-notification", "action", allow_duplicate=True),
    Output("config-notification", "title", allow_duplicate=True),
    Output("config-notification", "message", allow_duplicate=True),
    Output("config-notification", "color", allow_duplicate=True),
    Output("color-scheme-store", "data", allow_duplicate=True),
    Output("ui-scale-store", "data", allow_duplicate=True),
    Output("plot-theme-store", "data", allow_duplicate=True),
    Input("config-reset-confirm-btn", "n_clicks"),
    prevent_initial_call=True
)
def confirm_reset(n_clicks):
    if not n_clicks:
        return [dash.no_update] * 9
    reset_settings()
    return False, n_clicks, "show", "Success", "Settings reset to their defaults", "success", *get_appearance_settings()


@callback(
    Output("db-reset-modal", "opened", allow_duplicate=True),
    Input("db-reset-btn", "n_clicks"),
    prevent_initial_call=True
)
def reset_db(n_clicks):
    if n_clicks:
        return True
    return False

@callback(
    Output("config-latest-version-badge", "children"),
    Output("config-latest-version-badge", "color"),
    Output("config-version-status-badge", "children"),
    Output("config-version-status-badge", "color"),
    Output("config-version-status-badge", "style"),
    Input("version-check-store", "data"),
)
def _update_version_badges(data):
    if not data:
        return "Checking...", "gray", "", "gray", {"display": "none"}
    if data.get("error"):
        return "Unavailable", "danger", "Check failed", "danger", {"display": "inline-flex"}
    latest = data.get("latest_version", "unknown")
    if data.get("update_available"):
        return latest, "success", "Update available", "success", {"display": "inline-flex"}
    return latest, "brand", "Up to date", "success", {"display": "inline-flex"}


@callback(
    Output("db-reset-modal", "opened", allow_duplicate=True),
    Input("db-reset-cancel-btn", "n_clicks"),
    Input("db-reset-confirm-btn", "n_clicks"),
    prevent_initial_call=True
)
def close_db_reset_modal(n_clicks_cancel, n_clicks_confirm):
    ctx = dash.callback_context
    if not ctx.triggered:
        return False
    button_id = ctx.triggered[0]['prop_id'].split('.')[0]
    
    if button_id == "db-reset-confirm-btn" and n_clicks_confirm:
        from deeranalysis.utils.database import reset_db
        reset_db()
        return False  # Close the modal after confirming reset
    elif button_id == "db-reset-cancel-btn" and n_clicks_cancel:
        return False  # Close the modal if cancel is clicked
    
    return dash.no_update  # Do not change modal state for other cases

