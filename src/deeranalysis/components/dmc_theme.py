"""
The styling of the app: colours, sizes, component defaults, plot styles and shared layouts.

Mantine makes the colours available to `assets/dmc.css` and the JavaScript files as CSS variables,
e.g. `--mantine-color-brand-6`. Use the names in `COLOURS` (and "gray" for neutral elements)
instead of other colours, and `STYLES` for layouts that are used more than once.
"""

# Ten shades per colour, from light to dark. Shade 6 is used for filled elements.
COLOURS = {
    # Light orange. Shade 7 is the logo colour
    "brand": ["#FFF6EC", "#FDEBD7", "#FAD9B4", "#F6C68F", "#F4BC7E",
              "#F0B06A", "#EDA659", "#DB7C17", "#A85A0C", "#7F430A"],
    "success": ["#EBFBEE", "#D3F9D8", "#B2F2BB", "#8CE99A", "#69DB7C",
                "#51CF66", "#40C057", "#37B24D", "#2F9E44", "#2B8A3E"],
    "warning": ["#FFF9DB", "#FFF3BF", "#FFEC99", "#FFE066", "#FFD43B",
                "#FCC419", "#FAB005", "#F59F00", "#F08C00", "#E67700"],
    "danger": ["#FFF5F5", "#FFE3E3", "#FFC9C9", "#FFA8A8", "#FF8787",
               "#FF6B6B", "#FA5252", "#F03E3E", "#E03131", "#C92A2A"],
}

# Plots: one dark (model) and light (data) colour per dataset or fit
colour_scheme_dark = ['#7C37DB', '#DB7C17', '#166122', '#1785DB', '#DB1766']
colour_scheme_light = ['#A787D6', '#EDA659', '#67B875', '#6BB5E8', '#E867A8']
PLOT_GREY = "#ACACAC"
PLOT_LAYOUT = {
    "font": {"size": 11},
    "margin": {"l": 50, "r": 20, "t": 50, "b": 40},
    "xaxis": {"tickfont": {"size": 10}},
    "yaxis": {"tickfont": {"size": 10}},
    "legend": {"font": {"size": 10}},
}

# Sizes at a UI scale of 1, in px and in rem for the headings
FONT_SIZES = {"xs": 12, "sm": 14, "md": 16, "lg": 18, "xl": 20}
SPACING = {"xs": 4, "sm": 6, "md": 10, "lg": 14, "xl": 18}
HEADING_SIZES = {"h1": 2.5, "h2": 2.0, "h3": 1.5, "h4": 1.2, "h5": 1.0, "h6": 0.8}
NAVBAR_WIDTH = 250
LOGO_HEIGHT = 50

COMPONENT_SIZES = {
    "Button": "xs", "Select": "xs", "TextInput": "xs", "NumberInput": "xs", "Switch": "xs", "Checkbox": "xs",
    "CheckboxGroup": "xs", "InputWrapper": "xs", "Tabs": "sm", "NavLink": "sm", "Text": "sm",
}

_DASHED_BOX = {"borderWidth": "2px", "borderStyle": "dashed", "borderRadius": "var(--mantine-radius-sm)",
               "cursor": "pointer"}
_COLUMN = {"display": "flex", "flexDirection": "column"}

STYLES = {
    "page": {"padding": "20px"},
    "results_column": {**_COLUMN, "height": "calc(100vh - 160px)", "gap": "12px"},
    "fill_column": {**_COLUMN, "flex": "1", "minHeight": 0},
    "fill_scroll": {"flex": "1", "minHeight": 0, "overflow": "auto"},
    "metadata": {"maxHeight": "28vh", "overflow": "auto", "padding": "10px"},
    "input_row": {"display": "flex", "flexDirection": "row", "alignItems": "flex-end", "gap": "8px"},
    "input_row_item": {"flex": "1 1 0"},
    "input_row_button": {"marginTop": "25px"},
    "metric_card": {"textAlign": "center", "minWidth": 120},
    "dropzone": {**_DASHED_BOX, "width": "100%", "borderColor": "var(--mantine-color-brand-3)",
                 "backgroundColor": "var(--mantine-color-brand-light)"},
}


def file_slot_style(colour):
    """Style of a dashed box for a single file, in one of the `COLOURS`."""
    return {**_DASHED_BOX, "borderColor": f"var(--mantine-color-{colour}-4)",
            "backgroundColor": f"var(--mantine-color-{colour}-light)"}


def mantine_theme(scale=None):
    """Mantine theme of the app, with the text and spacing scaled by the UI scale."""
    scale = scale or 1.0
    return {
        "colors": COLOURS,
        "primaryColor": "brand",
        "primaryShade": 6,
        "autoContrast": True,  # Dark text on light orange
        "luminanceThreshold": 0.4,
        "fontSizes": {k: f"{v * scale:.1f}px" for k, v in FONT_SIZES.items()},
        "spacing": {k: f"{v * scale:.1f}px" for k, v in SPACING.items()},
        "headings": {
            "fontWeight": "700",
            "sizes": {k: {"fontSize": f"{v * scale:.3f}rem", "lineHeight": "1.2"} for k, v in HEADING_SIZES.items()},
        },
        "components": {k: {"defaultProps": {"size": v}} for k, v in COMPONENT_SIZES.items()},
    }
