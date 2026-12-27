"""Tests for the metadata of a dataset."""
import base64
import json
from pathlib import Path

from dash import no_update

from deeranalysis.components.metadata_table import metadata_view, update_metadata
from deeranalysis.utils.file_parser import parse_file_group

BRUKER_FILE = Path(__file__).parent / "data" / "benchmark" / "data_multi_lab5"
CONTENT_ID = {"type": "metadata-content", "page": "upload"}


def to_text(component):
    return json.dumps(component, default=lambda c: c.to_plotly_json() if hasattr(c, "to_plotly_json") else str(c), ensure_ascii=False)


def table_rows(table):
    return [tuple(cell.children for cell in row.children) for row in table.children.children]


def test_metadata_view():
    program = "begin defs\nend defs"
    table, accordion = metadata_view({
        "title": "Sample", "datetime": "2024-01-02T03:04:05", "freq": 33.9362521, "nshots": 20,
        "tau1": 400.0, "deadtime": 120.0, "operator": "me", "empty": None, "PlsSPELPrgTxt": program,
    }, "upload")
    assert table_rows(table) == [
        ("Title", "Sample"), ("Measured", "2024-01-02 03:04:05"), ("Frequency", "33.936252 GHz"), ("Shots per point", "20"),
    ]
    assert [item.value for item in accordion.children] == ["other", "PlsSPELPrgTxt"]
    text = to_text(accordion)
    assert "Other parameters (1)" in text and "Pulse program" in text and text.count(json.dumps(program)) == 4  # Shown and copied, on the page and expanded
    assert "tau1" not in text and "deadtime" not in text


def test_metadata_view_without_metadata():
    assert "No metadata" in to_text(metadata_view(None, "upload"))


def test_update_metadata():
    assert "Load a dataset" in to_text(update_metadata(None, None, CONTENT_ID))

    store = {"attrs": {"title": "a", "file_format": "csv"}}
    shown = json.loads(to_text(update_metadata(store, None, CONTENT_ID)))
    assert update_metadata({**store, "mask": [1]}, shown, CONTENT_ID) is no_update  # Keeps the open items
    assert update_metadata({"attrs": {"title": "b"}}, shown, CONTENT_ID) is not no_update


def test_metadata_of_bruker_file():
    files = [BRUKER_FILE.with_suffix(suffix) for suffix in (".DSC", ".DTA")]
    contents = ["data:application/octet-stream;base64," + base64.b64encode(f.read_bytes()).decode() for f in files]
    store = parse_file_group(contents, [f.name for f in files])[0]
    labels = [label for label, _ in table_rows(metadata_view(store["attrs"], "upload")[0])]
    assert {"Title", "Magnetic field", "Frequency", "Repetition time", "Scans"} <= set(labels)
