import hashlib
import json
import numbers
import re

from dash import html, dcc, callback, Input, Output, State, MATCH, no_update
import dash_mantine_components as dmc
import dash_ag_grid as dag
from dash_iconify import DashIconify

MAX_LEN = 80  # Longer texts are shown in their own accordion item

# Label and unit of the metadata that is always shown for a dataset
MAIN_METADATA = {
    "title": ("Title", ""),
    "datetime": ("Measured", ""),
    "seq_name": ("Sequence", ""),
    "B": ("Magnetic field", "G"),
    "freq": ("Frequency", "GHz"),
    "reptime": ("Repetition time", "µs"),
    "nshots": ("Shots per point", ""),
    "shots": ("Shots per point", ""),
    "nscans": ("Scans", ""),
    "nAvgs": ("Scans", ""),
    "file_format": ("File format", ""),
}
LONG_TEXTS = {"PlsSPELPrgTxt": "Pulse program", "PlsSPELGlbTxt": "Pulse program variables"}
EMPTY_TEXT = dmc.Text("Load a dataset to see its metadata.", size="sm", c="dimmed")


def _format_value(value, unit=""):
    if isinstance(value, numbers.Real) and not isinstance(value, bool):
        value = f"{value:.8g}"
    elif isinstance(value, (list, tuple)):
        value = ", ".join(map(str, value))
    return f"{value} {unit}".strip()


def metadata_table(rows):
    """Table with the label and value of each row."""
    return dmc.Table(dmc.TableTbody([
        dmc.TableTr([dmc.TableTd(label, w="35%", c="dimmed"), dmc.TableTd(value)]) for label, value in rows
    ]), layout="fixed", style={"overflowWrap": "anywhere"})


def _text_block(text, max_height, button=None):
    """Long text with a button to copy it, and optionally another button."""
    return html.Div([
        dmc.Group([dcc.Clipboard(content=text, title="Copy"), button], gap="xs", justify="flex-end", mb="xs"),
        dmc.Code(text, block=True, style={"maxHeight": max_height, "overflow": "auto"}),
    ])


def _text_item(key, text, page):
    """Accordion item with a long text, such as a pulse program, that can be expanded to a large window."""
    title = LONG_TEXTS.get(key, key)
    expand = dmc.ActionIcon(
        DashIconify(icon="mdi:arrow-expand"), id={"type": "metadata-expand-btn", "page": page, "key": key},
        variant="subtle", size="sm", n_clicks=0, **{"aria-label": f"Expand {title.lower()}"},
    )
    return dmc.AccordionItem([
        dmc.AccordionControl(title),
        dmc.AccordionPanel([
            _text_block(text, "40vh", expand),
            dmc.Modal(_text_block(text, "75vh"), id={"type": "metadata-text-modal", "page": page, "key": key},
                      title=title, size="80%", zIndex=300),
        ]),
    ], value=key)


def metadata_view(attrs, page):
    """Summary of the metadata of a dataset, with other parameters and long texts in an accordion.

    The delays are left out, as they are shown in their own table.
    """
    if not attrs:
        return dmc.Text("No metadata available.", size="sm", c="dimmed")
    attrs = {k: v for k, v in attrs.items() if v not in (None, "") and not re.fullmatch(r"tau\d|deadtime", k)}
    if isinstance(attrs.get("datetime"), str):
        attrs["datetime"] = attrs["datetime"].replace("T", " ")
    texts = {k: v for k, v in attrs.items() if isinstance(v, str) and (len(v) > MAX_LEN or "\n" in v)}
    main = [(label, _format_value(attrs[k], unit)) for k, (label, unit) in MAIN_METADATA.items() if k in attrs and k not in texts]
    other = [(k, _format_value(v)) for k, v in attrs.items() if k not in MAIN_METADATA and k not in texts]

    items = [_text_item(k, v, page) for k, v in texts.items()]
    if other:
        items.insert(0, dmc.AccordionItem([
            dmc.AccordionControl(f"Other parameters ({len(other)})"), dmc.AccordionPanel(metadata_table(other)),
        ], value="other"))
    return [metadata_table(main), dmc.Accordion(items, multiple=True, variant="separated", mt="sm")]


def metadata_section(page):
    """Accordion with the metadata of the dataset in the dataset-store of a page."""
    return dmc.Accordion(dmc.AccordionItem([
        dmc.AccordionControl("Metadata"),
        dmc.AccordionPanel(html.Div(EMPTY_TEXT, id={"type": "metadata-content", "page": page})),
    ], value="metadata"), value="metadata", mt="md")


@callback(
    Output({"type": "metadata-content", "page": MATCH}, "children"),
    Input({"type": "dataset-store", "page": MATCH}, "data"),
    State({"type": "metadata-content", "page": MATCH}, "children"),
    State({"type": "metadata-content", "page": MATCH}, "id"),
)
def update_metadata(store, current, content_id):
    if store is None:
        return EMPTY_TEXT
    # The store also changes with tmin and the mask, which should not close the open items
    key = hashlib.md5(json.dumps(store["attrs"], default=str).encode()).hexdigest()
    if current and current["props"].get("key") == key:
        return no_update
    return html.Div(metadata_view(store["attrs"], content_id["page"]), key=key)


@callback(
    Output({"type": "metadata-text-modal", "page": MATCH, "key": MATCH}, "opened"),
    Input({"type": "metadata-expand-btn", "page": MATCH, "key": MATCH}, "n_clicks"),
    prevent_initial_call=True,
)
def expand_metadata_text(n_clicks):
    return bool(n_clicks)


delays_columnDefs = lambda editable: [
    {"field": "parameter", "headerName": "Parameter", "editable": False},
    {"field": "value", "headerName": "Value (ns)", "editable": editable},
]

def build_delays_AGgrid(dataset,page_id,editable=False):
    rowData = [{"parameter": k, "value": v} for k, v in dataset.delays.items()]
    return dag.AgGrid(
        id={"type": "delays-grid", "page": page_id},
        columnDefs=delays_columnDefs(editable),
        rowData=rowData,
        className="ag-theme-alpine",
        dashGridOptions={"domLayout": "autoHeight"},
    )
