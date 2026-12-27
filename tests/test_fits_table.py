"""Tests for deleting several fits of a dataset at once."""
import tempfile

import pytest

from deeranalysis.components.fits_table import delete_selected_fits, update_delete_button
from deeranalysis.utils import database as db


@pytest.fixture()
def fit_ids():
    with tempfile.TemporaryDirectory() as tmp:
        db.init_db(tmp)
        session = db.get_session()
        dataset = db.Dataset(name="a", project="b", sample="c", t=[0], V=[1], V_im=[0])
        dataset.fits = [db.Fit(name=str(i), engine="DeerLab", t=[0], model=[1], r=[1], P_model=[1], PUncert={},
                               fit_type="Global", pathways=[1]) for i in range(4)]
        session.add(dataset)
        session.flush()
        ids = [fit.id for fit in dataset.fits]
        # The fits 0 and 1, and 2 and 3, belong together
        session.execute(db.fit_siblings.insert().values(
            [{"fit_id": ids[a], "sibling_fit_id": ids[b]} for a, b in ((0, 1), (1, 0), (2, 3), (3, 2))]))
        session.execute(db.fit_global_datasets.insert().values([{"fit_id": i, "dataset_id": dataset.id} for i in ids]))
        session.commit()
        session.close()
        yield ids
        db.engine = None
        db.Session = None


def test_delete_selected_fits(fit_ids):
    rows = [{"id": i, "Name": str(i)} for i in fit_ids]
    opened, left, selected = delete_selected_fits(1, rows[:2], rows)
    assert (opened, left, selected) == (False, rows[2:], [])

    session = db.get_session()
    assert [i for i, in session.query(db.Fit.id)] == fit_ids[2:]
    assert set(session.execute(db.fit_siblings.select())) == {(fit_ids[2], fit_ids[3]), (fit_ids[3], fit_ids[2])}
    assert {row.fit_id for row in session.execute(db.fit_global_datasets.select())} == set(fit_ids[2:])
    assert session.query(db.Dataset).count() == 1
    session.close()


def test_delete_button():
    assert update_delete_button([]) == ("Delete selected", True)
    assert update_delete_button([{"id": 1}]) == ("Delete 1 fit", False)
    assert update_delete_button([{"id": 1}, {"id": 2}]) == ("Delete 2 fits", False)
