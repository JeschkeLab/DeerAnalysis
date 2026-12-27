import dash
from dash import html, dcc, callback, Input, Output, State
import dash_bootstrap_components as dbc
import dash_mantine_components as dmc
from deeranalysis.utils.database import get_session, Dataset, Fit
from sqlalchemy import func
from sqlalchemy.orm import selectinload
from dash_iconify import DashIconify

import numpy as np
import dash_ag_grid as dag
import plotly.graph_objs as go
from deeranalysis.utils import create_subplot_figure,dataarray_from_database_entry
from deeranalysis.utils.deerlab_options import plotly_deerlab
from deeranalysis.components.data_viewer import plot_upload
from deeranalysis.components.download_modal import create_dataset_download_modal, create_fit_download_modal
from deeranalysis.components.fits_table import fits_table
from deeranalysis.components.metadata_table import metadata_view, metadata_table

from deeranalysis.components.dmc_theme import STYLES
dash.register_page(__name__, path='/')
page_id = "datasets-page"

columnDefs = [
    {'field': 'Title',
     'filter': 'agTextColumnFilter',
},
    {'field': 'Project',
     'filter': 'agTextColumnFilter',
},
    {'field': 'Sample',
     'filter': 'agTextColumnFilter',
},
    {'field': 'Experiment',
     'filter': 'agTextColumnFilter',
},
{'field': 'Measurement Date',
     'filter': 'agDateColumnFilter',
     
},
    {'field': '# Fits',"width": 120,},
    {
        "field": "Open",
        "headerName": "",
        "cellRenderer": "DMC_DualIconButton",
        "cellRendererParams": {
            "leftIcon": "mdi:open-in-new",
            "rightIcon": "mdi:download-outline",
            "color": "brand",
            "size": "sm",
            "radius": "sm",
        },
        "width": 80,
        "suppressSizeToFit": True,
        "sortable": False,
        "filter": False,
    },
]
fits_columnDefs = [
    {'field': 'Fit Name', 'filter': 'agTextColumnFilter'},
    {'field': 'Engine', 'filter': 'agTextColumnFilter', 'width': 100},
    {'field': 'Type', 'filter': 'agTextColumnFilter', 'width': 150},
    {'field': 'Pathways', 'filter': 'agTextColumnFilter',"width": 120,},
    {'field': 'RMSD',"width": 120,},
    {
        "field": "Open",
        "headerName": "",
        "cellRenderer": "DMC_DualIconButton",
        "cellRendererParams": {
            "leftIcon": "mdi:open-in-new",
            "rightIcon": "mdi:download-outline",
            "color": "brand",
            "size": "sm",
            "radius": "sm",
        },
        "width": 80,
        "suppressSizeToFit": True,
        "sortable": False,
        "filter": False,
    },
]

layout = html.Div([
    dmc.Title("Datasets", order=1, mb="md"),
    dmc.Divider(mb="lg"),

    dcc.Location(id="datasets-redirect", refresh=True),
    create_dataset_download_modal(page_id = page_id),
    create_fit_download_modal(page_id = page_id),

    dbc.Row([
        dbc.Col([
            # dbc.Row([
            #     dbc.Col([html.H4("Existing Datasets")], width="auto"),
            #     dbc.Col([dbc.Button("Refresh", id="refresh-datasets-btn", color="primary", size="sm", n_clicks=0)], width="auto"),
            # ], className="align-items-center g-2 mb-2"),
            dmc.Group([dmc.Title("Existing Datasets", order=3),
                       dmc.ActionIcon(DashIconify(icon="mdi:refresh", width=18), id="refresh-datasets-btn", variant="outline", color="brand",n_clicks=0)], mb="md"),
            html.Div(
                dag.AgGrid(
                    id="datasets_table",
                    columnDefs=columnDefs,
                    defaultColDef={"sortable": True, "resizable": True},
                    rowData=[],
                    getRowId="params.data.id",
                    className="ag-theme-alpine",
                    columnSize="sizeToFit",
                    style={"height": "100%", "width": "100%"},
                    dashGridOptions={"rowSelection": "single"},
                ),
                style={"flex": "1", "minHeight": "0", "width": "100%", "overflow": "auto"}
            ),

            dbc.Row([
                dbc.Col([
                    dmc.Button(
                        "Show details for selected dataset",
                        id="collapse-button",
                        # color="primary",
                        # size="sm",
                        # n_clicks=0,
                    ),
                ], width="auto"),
            ], className="my-2 g-2"),

            dbc.Collapse(
                id="collapse-content",
                is_open=False,
                children=dmc.Tabs(
                    id="details-tabs",
                    value="fits",
                    children=[
                        dmc.TabsList([
                            dmc.TabsTab("Fits", value="fits"),
                            dmc.TabsTab("Metadata & Delays", value="metadata"),
                        ]),
                        dmc.TabsPanel(
                            value="fits",
                            children=fits_table(page_id, fits_columnDefs, height="calc(28vh - 40px)"),
                        ),
                        dmc.TabsPanel(
                            value="metadata",
                            children=html.Div(
                                id="metadata-content",
                                style=STYLES["metadata"],
                            ),
                        ),
                    ],
                ),
                style={"height": "35vh"},
            ),

        ], width=8, style={"display": "flex", "flexDirection": "column", "height": "calc(100vh - 220px)", "overflow": "hidden"}),

        dbc.Col([
            dcc.Graph(
                id="datasets-graph",
                figure=plot_upload(None,correct_phase=False,masking_enabled=False),
                style={"height": "400px"}
            ),
        ], width=4),
    ], style={"flex": "1", "overflow": "hidden"}),
], style={"height": "calc(100vh - 100px)", "display": "flex", "flexDirection": "column", "overflow": "hidden"})

@callback(
    Output("datasets_table", "rowData"),
    Input("refresh-datasets-btn", "n_clicks")
)
def update_datasets_table(n_clicks):
    if n_clicks is None:
        return dash.no_update
    session = get_session()
    if session is None:
        return dash.no_update

    fit_count = (
        session.query(func.count(Fit.id))
        .filter(Fit.dataset_id == Dataset.id)
        .correlate(Dataset)
        .scalar_subquery()
    )
    rows = session.query(
        Dataset.id,
        Dataset.name,
        Dataset.project,
        Dataset.sample,
        Dataset.exp,
        Dataset.measured_at,
        fit_count.label('n_fits'),
    ).all()
    session.close()

    data = []
    for row in rows:
        data.append({
            'Title': row.name,
            'Project': row.project,
            'Sample': row.sample,
            'Experiment': row.exp,
            '# Fits': row.n_fits,
            'Measurement Date': row.measured_at.strftime("%Y-%m-%d %H:%M:%S") if row.measured_at else '',
            'Open': '',
            'id': row.id,
        })

    return data

@callback(
    Output("collapse-content", "is_open"),
    Input("collapse-button", "n_clicks"),
    State("collapse-content", "is_open"),
    prevent_initial_call=True,
)
def toggle_collapse(n_clicks, is_open):
    return not is_open


@callback(
    Output({"type": "fits-table", "page": page_id}, "rowData"),
    Output("metadata-content", "children"),
    Input("datasets_table", "selectedRows"),
    prevent_initial_call=True,
)
def populate_details(selected_rows):
    if not selected_rows:
        return [], html.P("No dataset selected.", className="text-muted")

    dataset_title = selected_rows[0].get('Title')
    dataset_id = selected_rows[0].get('id')
    session = get_session()
    dataset = (
        session.query(Dataset)
        .options(selectinload(Dataset.fits).load_only(Fit.id, Fit.name, Fit.engine, Fit.fit_type, Fit.pathways))
        .filter_by(id=dataset_id)
        .first()
    )

    if not dataset:
        session.close()
        return [], html.P("Dataset not found.", className="text-muted")

    # --- Fits tab ---
    fits_data = []
    if dataset.fits:
        for fit in dataset.fits:
            fits_data.append({
                'Fit Name': getattr(fit, 'name', ''),
                'Engine': getattr(fit, 'engine', ''),
                'Type': getattr(fit, 'fit_type', ''),
                'Pathways': getattr(fit, 'pathways', ''),
                'RMSD': getattr(fit, 'rmsd', ''),
                'Date': str(getattr(fit, 'date', '')),
                'id': fit.id,
            })

    # --- Metadata tab ---
    delays = [(name, f"{value} ns") for name, value in (dataset.delays or {}).items()]
    metadata = [
        html.Div(metadata_view(dataset.meta, page_id)),
        dmc.Title("Delays", order=5, mt="md", mb="xs"),
        metadata_table(delays) if delays else html.P("No delays available.", className="text-muted"),
    ]

    session.close()
    return fits_data, metadata


@callback(
    Output("datasets-graph", "figure"),
    Input("datasets_table", "selectedRows"),
    prevent_initial_call=True,
)
def update_graph_on_selection(selected_rows):
    """Automatically show the selected dataset in the comparison graph."""
    if not selected_rows:
        return create_subplot_figure()

    row = selected_rows[0]
    dataset_id = row.get('id')

    session = get_session()
    dataset_entry = session.query(Dataset).filter_by(id=dataset_id).first()
    dataset = dataarray_from_database_entry(dataset_entry)
    
    dataset = dataset.assign_coords(t=dataset.t.values)
    session.close()

    if dataset is None:
        return plot_upload(None,correct_phase=False,masking_enabled=False)  # Return an empty plot or a placeholder


    fig = plot_upload(dataset_entry,correct_phase=False,masking_enabled=False)
    
    return fig


@callback(
    Output("datasets-redirect", "pathname"),
    Output({"type": "dataset-dl-modal",'page': page_id}, "opened"),
    Output({"type": "dataset-dl-store",'page': page_id}, "data"),
    Input("datasets_table", "cellRendererData"),
    prevent_initial_call=True,
)
def dataset_buttons(cellRendererData):
    """Navigate to the dataset detail page when the Open button is clicked."""
    if cellRendererData is None or cellRendererData.get('colId') != 'Open':
        return dash.no_update
    action = (cellRendererData.get('value') or {}).get('action')
    ds_id = int(cellRendererData['rowId'])
    if action != 'left':  # only "open" navigates; "download" can be handled separately
        return dash.no_update, True, ds_id

    return f'/dataset/{ds_id}', dash.no_update, dash.no_update

@callback(
    Output("datasets-redirect", "pathname",allow_duplicate=True),
    Output({"type": "fit-dl-modal",'page': page_id}, "opened"),
    Output({"type": "fit-dl-store",'page': page_id}, "data"),
    Input({"type": "fits-table", "page": page_id}, "cellRendererData"),
    prevent_initial_call=True,
)
def fit_buttons(cellRendererData):
    """Navigate to the dataset detail page when the Open button is clicked."""
    if cellRendererData is None or cellRendererData.get('colId') != 'Open':
        return dash.no_update
    action = (cellRendererData.get('value') or {}).get('action')
    ds_id = int(cellRendererData['rowId'])
    if action != 'left':  # only "open" navigates; "download" can be handled separately
        return dash.no_update, True, ds_id

    return f'/fit/{ds_id}', dash.no_update, dash.no_update


@callback(
    Output("datasets_table", "rowTransaction"),
    Input({"type": "fits-table", "page": page_id}, "rowData"),
    State("datasets_table", "selectedRows"),
    prevent_initial_call=True,
)
def update_fit_count(fits, selected_rows):
    """Update the number of fits of the selected dataset after fits were deleted."""
    if not selected_rows or selected_rows[0]["# Fits"] == len(fits):
        return dash.no_update
    return {"update": [{**selected_rows[0], "# Fits": len(fits)}]}
