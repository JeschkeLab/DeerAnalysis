from functools import lru_cache
from pathlib import Path
import dash
from dash import dcc, html, callback, Input, Output, ALL, ctx, no_update
import dash_mantine_components as dmc
from dash_iconify import DashIconify
from deeranalysis.components.dmc_theme import STYLES

HELP_DIR = Path(__file__).parent.parent / "assets" / "help"

STYLE = {}

@lru_cache
def load_help(topic: str) -> tuple[str, str]:
    text = (HELP_DIR / f"{topic}.md").read_text(encoding="utf-8")
    # Use the first "# Heading" line as the modal title
    first, _, rest = text.partition("\n")
    if first.startswith("# "):
        return first[2:].strip(), rest
    return topic.replace("_", " ").title(), text

def help_button(topic: str, page="", size="lg", **kwargs):
    # The page is only needed if several buttons with the same topic are shown at once
    return dmc.ActionIcon(
        DashIconify(icon="material-symbols:help-outline", width=20),
        id={"type": "help-btn", "topic": topic, "page": page},
        size=size, variant="default", style={'marginTop': kwargs.pop('marginTop','25px')}, **kwargs,
    )

def with_help(component, topic, **kwargs):
    """An input with a button next to it that opens the help of a topic."""
    return html.Div([html.Div(component, style=STYLES["input_row_item"]), help_button(topic, **kwargs)],
                    style=STYLES["input_row"])

def help_modal():
    return dmc.Modal(
        id="help-modal", size="80%", opened=False, zIndex=300,  # in front of other modals
        styles={"title": {"fontSize": "var(--mantine-h1-font-size)", "fontWeight": 700}},
        children=dcc.Markdown(id="help-modal-content", mathjax=True,
                              link_target="_blank",
                              className="help-markdown",
                              style=STYLE),
    )

@callback(
    Output("help-modal", "opened"),
    Output("help-modal", "title"),
    Output("help-modal-content", "children"),
    Output({"type": "help-btn", "topic": ALL, "page": ALL}, "n_clicks"),
    Input({"type": "help-btn", "topic": ALL, "page": ALL}, "n_clicks"),
    prevent_initial_call=True,
)
def open_help(n_clicks):
    if not ctx.triggered_id or not any(n_clicks):
        return no_update, no_update, no_update, [no_update] * len(n_clicks)
    title, body = load_help(ctx.triggered_id["topic"])
    # The clicks are reset, as this is called again whenever buttons are added to the page
    return True, title, body, [0] * len(n_clicks)
