"""Checks that the pathway selection follows the experiment type of the selected dataset(s)."""
import deerlab as dl
import pytest
from dash import no_update

from deeranalysis.components.fit_page_components import update_pathways
from deeranalysis.utils import database as db
from deeranalysis.utils.deerlab_options import experiment_type_options


@pytest.fixture()
def ids(tmp_path):
    """Dataset ids by experiment type, as strings like those from the dropdown."""
    db.init_db(str(tmp_path))
    session = db.get_session()
    datasets = [db.Dataset(name=exp, project="p", sample="s", t=[0.0], V=[1.0], exp=exp)
                for exp in ["single", "3pDEER", "4pDEER", "5pDEER", "Unknown"]]
    session.add_all(datasets)
    session.commit()
    yield {ds.exp: str(ds.id) for ds in datasets} | {None: None}
    session.close()
    db.engine.dispose()
    db.engine = None
    db.Session = None


@pytest.mark.parametrize("exps, n", [
    ("single", 1), ("3pDEER", 2), ("4pDEER", 4), ("5pDEER", 5), ("Unknown", 5), (None, 5),
    (["3pDEER", "4pDEER"], 4), (["4pDEER", "5pDEER"], 5), ([], 5),
])
def test_number_of_options(ids, exps, n):
    dataset_ids = [ids[e] for e in exps] if isinstance(exps, list) else ids[exps]
    checkboxes, value, _ = update_pathways(dataset_ids, ["1"])
    assert [c.value for c in checkboxes] == [str(i) for i in range(1, n + 1)]
    assert value is no_update


@pytest.mark.parametrize("exp, selected, dataset_changed, expected, warns", [
    # Pathways without a checkbox are deselected
    ("4pDEER", ["1", "5"], False, ["1"], False),
    ("4pDEER", ["5"], True, ["1"], False),
    ("4pDEER", [], False, no_update, False),
    # Pathway 5 is selected with a 5-pulse dataset, and there is a warning if it is then deselected
    ("5pDEER", ["1"], True, ["1", "5"], False),
    ("5pDEER", ["1", "5"], True, no_update, False),
    ("5pDEER", ["1"], False, no_update, True),
    ("5pDEER", [], False, no_update, True),
])
@pytest.mark.parametrize("as_list", [False, True])
def test_selection_and_warning(ids, exp, selected, dataset_changed, expected, warns, as_list):
    _, value, warning = update_pathways([ids[exp]] if as_list else ids[exp], selected, dataset_changed)
    assert value == expected
    assert (warning is not None and "Pathway 5" in warning.children) == warns


def test_options_match_deerlab():
    for option in experiment_type_options:
        if "model" in option:
            model = getattr(dl, option["model"])
            assert option["max_pathways"] <= len(model(*[1.0] * len(option["delays"]), pathways=None).harmonics)
