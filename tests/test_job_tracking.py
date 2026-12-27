"""Tests for the background jobs table (utils/job_tracking.py, utils/database.py Job model)."""
import tempfile

import numpy as np
import pytest

from deeranalysis.components.jobs_drawer import _render_page_jobs
from deeranalysis.utils import database as db
from deeranalysis.utils.job_dispatch import _bootstrap_kwargs
from deeranalysis.utils.logs_plugin import get_logs_api_db, set_logs_api_key
from deeranalysis.utils.job_tracking import (
    create_job, update_job, get_job, list_jobs, list_jobs_for_page,
    count_running_jobs, to_jsonable, clear_finished_jobs,
)


@pytest.fixture()
def temp_db():
    with tempfile.TemporaryDirectory() as tmp:
        db.init_db(tmp)
        yield tmp
        db.engine = None
        db.Session = None


def test_to_jsonable_converts_numpy():
    payload = {"a": np.array([1.0, 2.0]), "b": np.float64(3.5), "c": np.int64(2), "d": None}
    result = to_jsonable(payload)
    assert result == {"a": [1.0, 2.0], "b": 3.5, "c": 2, "d": None}
    assert isinstance(result["a"], list)
    assert isinstance(result["b"], float)
    assert isinstance(result["c"], int)


def test_create_and_get_job(temp_db):
    job_id = create_job("non-parametric_fit", page="non-parametric", label="my-dataset",
                         params={"dataset_id": 1, "distance_axis": np.array([1.5, 6.0])})
    job = get_job(job_id)
    assert job.status == "queued"
    assert job.job_type == "non-parametric_fit"
    assert job.label == "my-dataset"
    assert job.params["distance_axis"] == [1.5, 6.0]


def test_update_job(temp_db):
    job_id = create_job("parametric_fit", page="parametric", label="ds", params={})
    update_job(job_id, status="running")
    assert get_job(job_id).status == "running"

    update_job(job_id, status="done", result_data={"t": [1, 2, 3]})
    job = get_job(job_id, with_result=True)
    assert job.status == "done"
    assert job.result_data == {"t": [1, 2, 3]}

    update_job(job_id, status="error", error="boom")
    job = get_job(job_id)
    assert job.status == "error"
    assert job.error == "boom"


def test_job_panel_shows_progress_of_current_job(temp_db):
    """AutoFit only shows its latest job, with the counts of each fit type. Other pages list recent jobs."""
    for page in ("autofit", "global"):
        for label in ("first", "second"):
            job_id = create_job("fit", page=page, label=label)
            update_job(job_id, status="running",
                       progress=[{"name": "Gaussian", "acceptable": 2, "rejected": 5, "total": 24}])
    panel = str(_render_page_jobs("autofit"))
    assert "second" in panel and "first" not in panel
    assert "2 acceptable · 5 rejected · 17 left" in panel
    assert "first" in str(_render_page_jobs("global"))


def test_result_data_is_deferred(temp_db):
    """Pollers must not load result_data (tens of MB per fit) unless asked for it."""
    job_id = create_job("parametric_fit", page="parametric", label="ds", params={})
    update_job(job_id, status="done", result_data={"t": [1, 2, 3]})
    for job in (get_job(job_id), *list_jobs(), *list_jobs_for_page("parametric")):
        assert "result_data" not in job.__dict__
    assert "result_data" in get_job(job_id, with_result=True).__dict__


def test_update_job_missing_id_is_noop(temp_db):
    update_job(999999, status="done")  # should not raise


def test_list_jobs_ordering_and_filtering(temp_db):
    id1 = create_job("non-parametric_fit", page="non-parametric", label="a", params={})
    id2 = create_job("parametric_fit", page="parametric", label="b", params={})
    id3 = create_job("non-parametric_fit", page="non-parametric", label="c", params={})

    all_jobs = list_jobs()
    assert [j.id for j in all_jobs][:3] == [id3, id2, id1]

    page_jobs = list_jobs_for_page("non-parametric")
    assert {j.id for j in page_jobs} == {id1, id3}


def test_count_running_jobs(temp_db):
    id1 = create_job("non-parametric_fit", page="non-parametric", label="a", params={})
    id2 = create_job("parametric_fit", page="parametric", label="b", params={})
    assert count_running_jobs() == 0

    update_job(id1, status="running")
    assert count_running_jobs() == 1

    update_job(id2, status="running")
    assert count_running_jobs() == 2

    update_job(id1, status="done")
    assert count_running_jobs() == 1




def test_clear_finished_jobs(temp_db):
    id_done = create_job("non-parametric_fit", page="non-parametric", label="a", params={})
    id_error = create_job("parametric_fit", page="parametric", label="b", params={})
    id_cancelled = create_job("background_fit", page="background", label="c", params={})
    id_queued = create_job("global_fit", page="global", label="d", params={})
    id_running = create_job("population_fit", page="population", label="e", params={})
    update_job(id_done, status="done")
    update_job(id_error, status="error")
    update_job(id_cancelled, status="cancelled")
    update_job(id_running, status="running")

    clear_finished_jobs()

    remaining_ids = {j.id for j in list_jobs()}
    assert remaining_ids == {id_queued, id_running}


def test_database_usage(temp_db):
    job_id = create_job("non-parametric_fit", page="non-parametric", label="my-dataset")
    update_job(job_id, status="done", result_data={"data": "x" * 1_000_000})
    usage = db.get_database_usage()
    assert usage["jobs"] == pytest.approx(1e6, rel=0.01)
    clear_finished_jobs()
    after = db.get_database_usage()
    assert after["jobs"] == 0
    assert after["deleted"] == pytest.approx(1e6, rel=0.01)
    assert after["total"] == usage["total"] == after["saved"] + after["deleted"]
    db.compact_db()
    compacted = db.get_database_usage()
    assert compacted["deleted"] == 0
    assert compacted["total"] < 0.2 * after["total"]


def test_max_workers_setting(temp_db):
    """Half of the cores by default, and never more than the computer has."""
    assert db.get_job_settings()[-1] == db.DEFAULT_MAX_WORKERS
    for saved, used in [(None, db.DEFAULT_MAX_WORKERS), (1, 1), (db.CPU_CORES + 5, db.CPU_CORES)]:
        db.save_job_settings(True, 20, saved)
        assert db.get_job_settings()[-1] == used
        assert _bootstrap_kwargs({"bootstrap_enabled": True, "bootstrap_samples": 50}) == {"bootstrap": 50, "bootcores": used}


def test_reset_settings(temp_db):
    """All settings return to their defaults, but the login of the logs API is kept."""
    def settings():
        return db.get_appearance_settings(), db.get_job_settings(), db.get_distance_axes(), db.get_link_pathways()

    defaults = settings()
    db.save_appearance_settings("dark", 1.5, "seaborn")
    db.save_job_settings(False, 5, 1)
    db.save_fit_settings({**db.DEFAULT_DISTANCE_AXES, "global": {"mode": "points", "step": 0.1, "points": 50}}, False)
    set_logs_api_key("https://example.com", "key")
    assert all(a != b for a, b in zip(settings(), defaults))

    db.reset_settings()
    assert settings() == defaults
    assert get_logs_api_db() == ("https://example.com", "key")
