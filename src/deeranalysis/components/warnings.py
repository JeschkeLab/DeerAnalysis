# Elements for displaying fitwarnings in the GUI. 

import dash_mantine_components as dmc
import dash
from dash import html, dcc, callback, Input, Output, State,clientside_callback, MATCH, ALL, ALLSMALLER
from dash_iconify import DashIconify
from deeranalysis.utils.deerlab_fitwarnings import check_fit_results, warnings_to_dict, warnings_from_dict,FitWarning
from deeranalysis.components.dmc_theme import STYLES

def warning_card(warning):
    if issubclass(type(warning), FitWarning):
        warning_title = warning.title
        warning_message = warning.message
        level = warning.level
    elif isinstance(warning, dict):
        warning_title = warning.get('title', 'Warning')
        warning_message = warning.get('message', 'This is a warning message.')
        level = warning.get('level', 'moderate')
    else:
        raise ValueError("Warning must be a FitWarning instance or a dictionary.")
    return dmc.Alert(warning_message, title=warning_title, color="danger" if level == "critical" else "warning",
                     icon=DashIconify(icon="mdi:alert-circle-outline", width=36))


def warning_counts(critical, moderate, size="sm", icon_width=16, **kwargs):
    """Numbers of critical and moderate warnings with their icons. None is shown as "–"."""
    children = []
    for label, icon, colour, count in (("Critical", "mdi:alert-circle-outline", "danger", critical),
                                       ("Moderate", "mdi:alert-outline", "warning", moderate)):
        children += [
            dmc.Tooltip(DashIconify(icon=icon, width=icon_width, color=f"var(--mantine-color-{colour}-text)"),
                        label=f"{label} Warnings", position="top", withArrow=True),
            dmc.Text("–" if count is None else f"{count}", size=size, fw=700, c=colour),
        ]
    return dmc.Group(children, **{"gap": 4, "wrap": "nowrap", **kwargs})


def number_of_warnings_children(critical, moderate, page_id):
    """
    Children of the number of warnings card, so that ``update_overview_cards``
    can re-render them when the fit results change.

    ``critical`` and ``moderate`` are the counts, or ``None`` when the fit has
    not been checked for warnings, which is shown as "–".
    """
    title = "Warnings"

    expand_button = dmc.ActionIcon(
        DashIconify(icon="mdi:arrow-expand", width=20, color="var(--mantine-color-dimmed)"),
        variant="transparent",
        size="lg",
        id={"type": "n_warnings_overview-expand-button", "page": page_id},
    )

    return [
        dmc.Box([
            dmc.Text(title, size="lg", fw=700, ta="center"),
            dmc.Box(expand_button, style={"position": "absolute", "top": 0, "right": 0}),
            ],
            style={"position": "relative"}
        ),
        warning_counts(critical, moderate, size="xl", icon_width=20, gap="md", justify="center"),
    ]


def number_of_warnings_card(critical, moderate, page_id):
    """
    based on fit_page_components overview_card

    Shares the ``overview-card`` id type with the other overview cards, under
    the metric ``"warnings"``, so that ``update_overview_cards`` updates it.
    """
    return dmc.Paper(
            number_of_warnings_children(critical, moderate, page_id),
            id={"type": "overview-card", "metric": "warnings", "page": page_id},
            withBorder=True,
            p="md",
            style=STYLES["metric_card"],
        )

    

def list_of_warnings_card(warnings):

    scroll_area_children = []
    for warning in warnings:
        card = warning_card(warning)
        scroll_area_children.append(card)


    return dmc.ScrollArea(
        dmc.Stack(scroll_area_children, gap="md"),
        mah=400,
        scrollbars="y",
        type="auto",
    )



def list_of_warnings_modal(page_id):

    children = dmc.Text("No warnings to display.", c="dimmed", size="md")
    modal = dmc.Modal(
        title="Warnings",
        id={"type": "n_warnings_overview-modal", "page": page_id},
        size="80%",
        children=[
            html.Div(children, style={"maxHeight": "400px", "overflowY": "auto"},id={"type": "n_warnings_overview-modal-content", "page": page_id}),
        ],
        centered=False,
        overlayProps={"opacity": 0.55, "blur": 3},
    )

    return modal

@callback(
    Output({"type": "n_warnings_overview-modal-content", "page": MATCH}, "children"),
    Input({"type": "n_warnings_overview-expand-button", "page": MATCH}, "n_clicks"),
    State({"type": "fit-results-store", "page": MATCH}, "data"),
    State({"type": "fit-results-store-multi", "page": MATCH}, "data"),
    prevent_initial_call=True,
)
def update_warnings_modal_content(n_, fit_results_store, fit_results_store_multi):
    # Every fit page renders both stores (single-fit pages use a dummy multi store),
    # so a single callback handles both and prefers the multi store when populated.
    if fit_results_store_multi is not None:
        fit_results_store = fit_results_store_multi
    if fit_results_store is None:
        return dash.no_update
    warnings = warnings_from_dict(fit_results_store.get('warnings') or [])

    if len(warnings) == 0:
        children = dmc.Text("No warnings to display.", c="dimmed", size="md")
    else:
        children = list_of_warnings_card(warnings)

    return children


@callback(
    Output({"type": "n_warnings_overview-modal", "page": MATCH}, "opened"),
    Input({"type": "n_warnings_overview-expand-button", "page": MATCH}, "n_clicks"),
    State({"type": "n_warnings_overview-modal", "page": MATCH}, "opened"),
    prevent_initial_call=True,
)
def open_warnings_modal(n_, opened):

    if n_:
        return not opened
    return opened
