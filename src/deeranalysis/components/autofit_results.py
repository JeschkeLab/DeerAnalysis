"""Tables with the acceptable and the excluded fits of an autofit."""
import dash_ag_grid as dag
import dash_mantine_components as dmc
from dash import dcc, html

import deeranalysis.components.fit_page_components as fpc
from deeranalysis.components.warnings import list_of_warnings_modal
from deeranalysis.utils.deerlab_fitwarnings import count_by_level, warnings_from_dict
from deeranalysis.utils.deerlab_options import autofit_colour


def _number_column(field, name, decimals=2, tooltip=None, width=60):
    return {"field": field, "headerName": name, "headerTooltip": tooltip, "minWidth": width, "width": width,
            "valueFormatter": {"function": f"params.value == null ? '–' : d3.format('.{decimals}f')(params.value)"}}


results_columns = [
    {"field": "name", "headerName": "Fit [pathways]", "minWidth": 155,
     "cellStyle": {"function": "({boxShadow: 'inset 5px 0 ' + params.data.colour, paddingLeft: '12px'})"}},
    {"colId": "expand", "headerName": "", "minWidth": 90, "sortable": False, "cellRenderer": "DMC_Button",
     "valueGetter": {"function": "'Expand'"}, "cellStyle": {"display": "flex", "alignItems": "center"},
     "cellRendererParams": {"variant": "light", "size": "compact-xs", "leftIcon": "mdi:chart-bell-curve"}},
    _number_column("chi2red", "χ²", tooltip="Reduced chi-squared. Close to 1 for a good fit."),
    _number_column("bic", "BIC", 0, "Bayesian information criterion, used to rank the fits. Lower is better."),
    _number_column("lam", "Mod. depth", width=90),
    _number_column("MNR", "MNR", 0, "Modulation-to-noise ratio"),
    _number_column("mean", "Mean (nm)", width=90),
    _number_column("std", "Std. dev. (nm)", width=112),
    {"field": "warnings", "headerName": "Warnings", "minWidth": 85, "sortable": False, "cellRenderer": "WarningsCellRenderer",
     "headerTooltip": "Click on the warnings of a fit to read them", "cellStyle": {"cursor": "pointer"}},
]


def results_summary(fits, title):
    """
    One-line conclusion of an autofit: how many fits are acceptable, their range of mean distances and the best one.

    Parameters
    ----------
    fits : list of dict
        The `fits` from `autofit`, best first.
    title : str
        Name of the dataset.
    """
    if not fits:
        return dmc.Alert("None of the models describe this dataset well. The reasons are listed below. "
                         "It can help to mask artefacts in the data, or to check its experiment type and delays.",
                         title=title, color="warning")
    means = [f"{fit['dist_stats']['mean']['value']:.2f}" for fit in fits]
    low, high = min(means, key=float), max(means, key=float)
    distance = low if low == high else f"{low}–{high}"
    count = "1 acceptable fit" if len(fits) == 1 else f"{len(fits)} acceptable fits"
    return dmc.Alert(f"{count}, mean distance {distance} nm. Best: {fits[0]['name']}.", title=title, color="brand")


def results_grid(grid_id):
    """Table comparing the acceptable fits, with a checkbox to select each of them. Its rows are `results_rows`."""
    return dag.AgGrid(id=grid_id, columnDefs=results_columns, rowData=[], className="ag-theme-alpine",
                      defaultColDef={"sortable": True, "resizable": True}, columnSize="responsiveSizeToFit",
                      getRowId="params.data.id", style={"height": None},
                      dashGridOptions={"domLayout": "autoHeight", "tooltipShowDelay": 300, "rowSelection": {
                          "mode": "multiRow", "checkboxes": True, "headerCheckbox": True,
                          "enableClickSelection": False}})


def results_rows(fits):
    """
    Rows of the table with the acceptable fits.

    Parameters
    ----------
    fits : list of dict
        The `fits` from `autofit`, best first. The `id` of each row is the index of its fit.
    """
    return [{"id": str(i), "name": fit["name"], "colour": autofit_colour(i),
             **{key: fit["gof"].get(key) for key in ("chi2red", "bic", "lam", "MNR")},
             **{key: fit["dist_stats"][key]["value"] for key in ("mean", "std")},
             "warnings": count_by_level(warnings_from_dict(fit["warnings"]))} for i, fit in enumerate(fits)]


def fit_modal(page_id):
    """
    Window with the plot and result tabs that a fit has on its own page.

    It is filled by the shared callbacks of the fit pages from its `fit-results-store`, so `page_id` must be unique.
    """
    code_tab, code_panel = fpc.fit_results_tab(page_id)
    lcurve_tab, lcurve_panel = fpc.L_curve_tab(page_id)
    code_tab.id, lcurve_tab.id = f"{page_id}-code-tab", f"{page_id}-lcurve-tab"
    return html.Div([
        dcc.Store(id={"type": "fit-results-store", "page": page_id}),
        dmc.Modal(html.Div([
            fpc.fit_plot(page_id),
            fpc.fit_results_tabs(fpc.overview_tab(page_id), (code_tab, code_panel), fpc.goodness_of_fit_tab(page_id),
                                 fpc.dist_stats_tab(page_id), (lcurve_tab, lcurve_panel),
                                 fpc.dipolar_spectrum_tab(page_id)),
        ], style={"display": "flex", "flexDirection": "column", "height": "80vh", "minHeight": 680, "gap": "12px"}),
            id=f"{page_id}-modal", size="90%", centered=True),
        list_of_warnings_modal(page_id),
    ])


def excluded_table(excluded):
    """Collapsed table of the excluded fits and why they were excluded."""
    if not excluded:
        return None
    return dmc.Accordion(dmc.AccordionItem([
        dmc.AccordionControl(f"{len(excluded)} rejected fits"),
        dmc.AccordionPanel(dmc.Table(data={"head": ["Fit [pathways]", "Reason"],
                                           "body": [[e["name"], e["reason"]] for e in excluded]},
                                     striped=True, highlightOnHover=True, withTableBorder=True, fz="sm")),
    ], value="excluded"))
