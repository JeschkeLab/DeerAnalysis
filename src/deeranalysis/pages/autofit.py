"""Fits a dataset with many models at once and compares the ones which describe it well."""
import dash
import dash_mantine_components as dmc
import numpy as np
from dash import Input, Output, State, callback, ctx, dcc, html, no_update
from dash_iconify import DashIconify
from deerlab import UQResult

import deeranalysis.components.fit_page_components as fpc
from deeranalysis.components.autofit_results import excluded_table, fit_modal, results_grid, results_rows, results_summary
from deeranalysis.components.jobs_drawer import queued_jobs_panel
from deeranalysis.components.warnings import list_of_warnings_card, list_of_warnings_modal
from deeranalysis.utils import dataarray_from_database_entry
from deeranalysis.utils.database import Dataset, get_session
from deeranalysis.utils.deerlab_fitwarnings import warnings_from_dict
from deeranalysis.utils.deerlab_options import plotly_autofit
from deeranalysis.utils.job_dispatch import save_fit_from_job
from deeranalysis.utils.job_tracking import create_job, get_job, update_job

dash.register_page(__name__, title="AutoFit")
page_id = "autofit"
fit_page_id = "autofit-fit"  # the window with a single fit

layout = html.Div([
    dmc.Title("AutoFit", order=1, mb="md"),
    dmc.Divider(mb="lg"),
    dmc.Grid([
        dmc.GridCol([
            dmc.Select(id="autofit-dataset", label="Select a dataset", searchable=True,
                       nothingFoundMessage="No datasets found"),
            dmc.Button("Run AutoFit", id="autofit-run-btn", fullWidth=True, mt="md",
                       leftSection=DashIconify(icon="mdi:magic-staff", width=20)),
            dmc.Text("Fits non-parametric and Gaussian models with every sensible combination of pathways, "
                     "and DeerNet if its models are downloaded. Shows the ones that describe the data well.", size="sm", c="dimmed", my="xs"),
            queued_jobs_panel(page_id),
        ], span=3),
        dmc.GridCol([
            html.Div(id="autofit-summary"),
            dcc.Graph(id="autofit-plot", figure=plotly_autofit(), style={"height": "50vh"},
                      config={"responsive": True, "toImageButtonOptions": {"format": "svg"}}),
            html.Div(results_grid("autofit-table"), id="autofit-table-container", style={"display": "none"}),
            dmc.Button("Save selected fits", id="autofit-save-btn", color="success", variant="outline", disabled=True,
                       my="sm", leftSection=DashIconify(icon="material-symbols:save", width=20)),
            html.Div(id="autofit-excluded"),
        ], span=9),
    ]),
    dcc.Store(id="autofit-results"),
    list_of_warnings_modal(page_id),
    fit_modal(fit_page_id),
])


@callback(
    Output("autofit-dataset", "data"),
    Input("url", "pathname"),
)
def update_datasets(_pathname):
    """List all datasets in the dropdown."""
    session = get_session()
    options = [{"label": name, "value": str(id)} for id, name in session.query(Dataset.id, Dataset.name)]
    session.close()
    return options


@callback(
    Output({"type": "pending-auto-load", "page": page_id}, "data", allow_duplicate=True),
    Input("autofit-run-btn", "n_clicks"),
    State("autofit-dataset", "value"),
    State("autofit-dataset", "data"),
    prevent_initial_call=True,
)
def queue_autofit(_n_clicks, dataset_id, datasets):
    """Queue an autofit of the selected dataset, which is shown once it has finished."""
    if not dataset_id:
        fpc.notify("No Dataset", "Please select a dataset first.", "mdi:alert-circle-outline", "warning")
        return no_update
    label = next((d["label"] for d in datasets if d["value"] == dataset_id), f"dataset {dataset_id}")
    fpc.notify("Fit Queued", f"Queued AutoFit for {label}.", "mdi:clock-outline", "brand")
    return create_job("auto_fit", page_id, label, {"dataset_id": dataset_id, "fit_name": "AutoFit"})


@callback(
    Output("autofit-results", "data"),
    Output("autofit-summary", "children"),
    Output("autofit-table", "rowData"),
    Output("autofit-table", "selectedRows"),
    Output("autofit-table-container", "style"),
    Output("autofit-excluded", "children"),
    Output("autofit-save-btn", "disabled"),
    Output({"type": "pending-auto-load", "page": page_id}, "data", allow_duplicate=True),
    Input("autofit-dataset", "value"),
    Input({"type": "job-load-request", "page": page_id}, "data"),
    prevent_initial_call=True,
)
def show_results(dataset_id, job_id):
    """Show the data of a newly selected dataset, or the results of a finished job."""
    job = None
    if ctx.triggered_id != "autofit-dataset":
        job = get_job(job_id, with_result=True) if job_id else None
        if job is None or job.status != "done" or not job.result_data:
            return (no_update,) * 8
        dataset_id = job.params["dataset_id"]

    session = get_session()
    entry = session.query(Dataset).filter_by(id=dataset_id).first() if dataset_id else None
    session.close()
    if entry is None:
        return None, None, [], [], {"display": "none"}, None, True, None
    dataset = dataarray_from_database_entry(entry)
    V = dataset.values.real
    results = {"t": dataset.t.values, "V": V / V.max(), "fits": []}
    if job is None:
        return results, None, [], [], {"display": "none"}, None, True, None

    fits, excluded = job.result_data["fits"], job.result_data["excluded"]
    results["job_id"] = job.id
    for fit in fits:
        uncertainty = UQResult.from_dict({k: np.array(v) if isinstance(v, list) else v
                                          for k, v in fit["PUncert"].items()})
        results["fits"].append({**{k: fit[k] for k in ("name", "t", "model", "background", "r", "P_model", "warnings")},
                                "ci": uncertainty.ci(95)})
    rows = results_rows(fits)
    return (results, results_summary(fits, job.label), rows, rows, None if fits else {"display": "none"},
            excluded_table(excluded), not fits, no_update)


@callback(
    Output("autofit-plot", "figure"),
    Input("autofit-results", "data"),
    Input("autofit-table", "selectedRows"),
    prevent_initial_call=True,
)
def update_plot(results, selection):
    """Plot the data with the selected fits."""
    return plotly_autofit(results, sorted(int(row["id"]) for row in selection or []))


@callback(
    Output({"type": "n_warnings_overview-modal", "page": page_id}, "opened", allow_duplicate=True),
    Output({"type": "n_warnings_overview-modal", "page": page_id}, "title", allow_duplicate=True),
    Output({"type": "n_warnings_overview-modal-content", "page": page_id}, "children", allow_duplicate=True),
    Input("autofit-table", "cellClicked"),
    State("autofit-results", "data"),
    prevent_initial_call=True,
)
def show_warnings(cell, results):
    """Show the warnings of a fit when they are clicked in the table."""
    fit = results["fits"][int(cell["rowId"])] if cell and cell["colId"] == "warnings" else None
    if not fit or not fit["warnings"]:
        return no_update, no_update, no_update
    return True, f"Warnings – {fit['name']}", list_of_warnings_card(warnings_from_dict(fit["warnings"]))


@callback(
    Output(f"{fit_page_id}-modal", "opened"),
    Output(f"{fit_page_id}-modal", "title"),
    Output({"type": "fit-results-store", "page": fit_page_id}, "data"),
    Output({"type": "fit-results-code", "page": fit_page_id}, "code"),
    Output({"type": "fit-plot-showpathways", "page": fit_page_id}, "checked"),
    Output(f"{fit_page_id}-code-tab", "style"),
    Output(f"{fit_page_id}-lcurve-tab", "style"),
    Input("autofit-table", "cellRendererData"),
    State("autofit-results", "data"),
    prevent_initial_call=True,
)
def expand_fit(button, results):
    """Show everything about a fit in the table, with the tabs that its own page has."""
    job = get_job(results["job_id"], with_result=True)
    if job is None:
        fpc.notify("Fit Not Found", "The results of this job have been deleted.", "mdi:alert-circle-outline", "warning")
        return (no_update,) * 7
    fit = job.result_data["fits"][int(button["rowId"])]
    return (True, f"{job.label} – {fit['name']}", {k: fit[k] for k in ("data", "gof", "dist_stats", "warnings")},
            fit["model_description"], False, {"display": "none"} if fit["engine"] == "DeerNet" else None,
            None if fit["fit_type"] == "Non-Parametric" else {"display": "none"})


@callback(
    Output({"type": "gof-plot", "page": fit_page_id}, "figure"),
    Output({"type": "l-curve-plot", "page": fit_page_id}, "figure"),
    Output({"type": "dist-stats-table", "page": fit_page_id}, "data"),
    Output({"type": "dip-spectrum-plot", "page": fit_page_id}, "figure"),
    Input({"type": "fit-results-store", "page": fit_page_id}, "data"),
    prevent_initial_call=True,
)
def update_fit_tabs(fit_dict):
    """Fill the tabs of the expanded fit."""
    return fpc.fit_tab_contents(fit_dict)


@callback(
    Input("autofit-save-btn", "n_clicks"),
    State("autofit-results", "data"),
    State("autofit-table", "selectedRows"),
    prevent_initial_call=True,
)
def save_selected(n_clicks, results, selection):
    """Save the selected fits to the dataset, unless they already are."""
    job = get_job(results["job_id"], with_result=True) if n_clicks and results and selection else None
    if job is None:
        fpc.notify("Nothing Saved", "Please select at least one fit.", "mdi:alert-circle-outline", "warning")
        return
    save_fit_from_job(job, {"fits": [job.result_data["fits"][int(row["id"])] for row in selection]})
    update_job(job.id, saved=True)
    fpc.notify("Fits Saved", f"The selected fits are saved to {job.label}.", "mdi:check-circle-outline", "success")
