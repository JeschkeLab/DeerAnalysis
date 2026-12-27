"""Table with the saved fits of a dataset, in which many fits can be selected and deleted."""
from dash import html, callback, ctx, Input, Output, State, MATCH, no_update
import dash_ag_grid as dag
import dash_mantine_components as dmc
from dash_iconify import DashIconify

from deeranalysis.utils.database import delete_fits


def _count(rows):
    return "1 fit" if len(rows) == 1 else f"{len(rows)} fits"


def fits_table(page, column_defs, rows=(), height="220px"):
    """
    Table with the fits of a dataset, a button to delete the selected fits and its confirmation window.

    Parameters
    ----------
    page : str
        Id of the page. The id of the table is `{"type": "fits-table", "page": page}`.
    column_defs : list of dict
        Columns of the table.
    rows : list of dict, optional
        Rows of the table, with the database id of the fit as `id`.
    height : str, optional
        Height of the table.
    """
    make_id = lambda kind: {"type": f"fits-{kind}", "page": page}
    return html.Div([
        dag.AgGrid(
            id=make_id("table"), columnDefs=column_defs, rowData=list(rows), getRowId="params.data.id",
            defaultColDef={"sortable": True, "resizable": True}, className="ag-theme-alpine", columnSize="responsiveSizeToFit",
            style={"height": height, "width": "100%"},
            # "Select all" only selects the fits that match the filters
            dashGridOptions={"rowSelection": {"mode": "multiRow", "checkboxes": True, "headerCheckbox": True,
                                              "selectAll": "filtered", "enableClickSelection": False}},
        ),
        dmc.Button("Delete selected", id=make_id("delete-btn"), color="danger", variant="outline", disabled=True, mt="xs",
                   leftSection=DashIconify(icon="mdi:trash", width=16)),
        dmc.Modal([
            dmc.Text(id=make_id("delete-text")),
            dmc.Group([
                dmc.Button("Cancel", id=make_id("cancel-btn"), variant="default"),
                dmc.Button("Delete", id=make_id("confirm-btn"), color="danger"),
            ], justify="flex-end", mt="md"),
        ], id=make_id("delete-modal"), title="Confirm Deletion", centered=True),
    ])


@callback(
    Output({"type": "fits-delete-btn", "page": MATCH}, "children"),
    Output({"type": "fits-delete-btn", "page": MATCH}, "disabled"),
    Input({"type": "fits-table", "page": MATCH}, "selectedRows"),
    prevent_initial_call=True,
)
def update_delete_button(selected):
    return (f"Delete {_count(selected)}", False) if selected else ("Delete selected", True)


@callback(
    Output({"type": "fits-delete-modal", "page": MATCH}, "opened"),
    Output({"type": "fits-delete-text", "page": MATCH}, "children"),
    Input({"type": "fits-delete-btn", "page": MATCH}, "n_clicks"),
    Input({"type": "fits-cancel-btn", "page": MATCH}, "n_clicks"),
    State({"type": "fits-table", "page": MATCH}, "selectedRows"),
    prevent_initial_call=True,
)
def confirm_deletion(n_delete, n_cancel, selected):
    if ctx.triggered_id["type"] == "fits-cancel-btn" or not selected:
        return False, no_update
    return True, f"Are you sure you want to delete {_count(selected)}? This action cannot be undone."


@callback(
    Output({"type": "fits-delete-modal", "page": MATCH}, "opened", allow_duplicate=True),
    Output({"type": "fits-table", "page": MATCH}, "rowData", allow_duplicate=True),
    Output({"type": "fits-table", "page": MATCH}, "selectedRows"),
    Input({"type": "fits-confirm-btn", "page": MATCH}, "n_clicks"),
    State({"type": "fits-table", "page": MATCH}, "selectedRows"),
    State({"type": "fits-table", "page": MATCH}, "rowData"),
    prevent_initial_call=True,
)
def delete_selected_fits(n_clicks, selected, rows):
    if not n_clicks or not selected:
        return False, no_update, no_update
    ids = {row["id"] for row in selected}
    delete_fits(ids)
    return False, [row for row in rows if row["id"] not in ids], []
