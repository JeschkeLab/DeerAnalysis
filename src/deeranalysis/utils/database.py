from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, DateTime, ForeignKey, JSON, LargeBinary, inspect, text, Table
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship, deferred
from datetime import datetime, timezone
import os



Base = declarative_base()

DEFAULT_MAX_CACHED_JOBS = 5
CPU_CORES = os.cpu_count() or 1
DEFAULT_MAX_WORKERS = max(1, CPU_CORES // 2)
#: Arguments of `distance_axis` for fits of single and of several datasets. Finer steps fit narrow distributions better,
#: but are much slower for global fits.
DEFAULT_DISTANCE_AXES = {
    "single": {"mode": "step", "step": 0.025, "points": 100},
    "global": {"mode": "step", "step": 0.05, "points": 100},
}

fit_global_datasets = Table('fit_global_datasets', Base.metadata,
    Column('fit_id', Integer, ForeignKey('fits.id', ondelete='CASCADE'), primary_key=True),
    Column('dataset_id', Integer, ForeignKey('datasets.id', ondelete='CASCADE'), primary_key=True)
)

fit_siblings = Table('fit_siblings', Base.metadata,
    Column('fit_id', Integer, ForeignKey('fits.id', ondelete='CASCADE'), primary_key=True),
    Column('sibling_fit_id', Integer, ForeignKey('fits.id', ondelete='CASCADE'), primary_key=True)
)
class Dataset(Base):
    __tablename__ = 'datasets'
    
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    project = Column(String, nullable=False)
    sample = Column(String, nullable=False)
    t = Column(JSON, nullable=False) # Time axis
    V = Column(JSON, nullable=False) # Signal
    V_im = Column(JSON, nullable=False,default={}) # Signal
    mask = Column(JSON, nullable=True, default=None) # Boolean array, same length as t: True = keep, False = masked
    exp = Column(String, default='Unknown') # 4pDEER, 5pDEER, etc.
    delays = Column(JSON, default={})
    meta = Column(JSON, default={})
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    measured_at = Column(DateTime, nullable=True, default=None)

    # Loaded on access (not joined): fits carry large blobs, so callers that need them
    # after closing the session must request them with selectinload(Dataset.fits).
    fits = relationship("Fit", back_populates="dataset", cascade="all, delete-orphan", lazy='select')

    @property
    def n_fits(self):
        return len(self.fits) if self.fits else 0

class Fit(Base):
    __tablename__ = 'fits'
    
    id = Column(Integer, primary_key=True)
    # Basic Info
    dataset_id = Column(Integer, ForeignKey('datasets.id'), nullable=False)
    name = Column(String, nullable=False)
    engine = Column(String, nullable=False) # 'DeerLab' or 'DeerNet'\
    dist_model = Column(JSON, nullable=True, default=None) # Model description for parametric fits
    bg_model = Column(String, nullable=True, default=None) # Background model name
    
    # Time domain data
    t = Column(JSON, nullable=False) # Fitted data model time axis
    model = Column(JSON, nullable=False) # Fitted data model
    background = Column(JSON, nullable=True, default=None) # Fitted background (if applicable)

    # Distance domain data
    r = Column(JSON,nullable=False) # r axis for the distance distribution
    P_model = Column(JSON, nullable=False) # Distance distribution model for all models
    PUncert = Column(JSON, nullable=False) # Uncertainty model for P


    gof = Column(JSON, nullable=True) # Goodness-of-fit metrics
    dist_stats = Column(JSON, nullable=True) # Distance distribution stats (mean, median, etc.)

    fit_type = Column(String, nullable=False) # 'parametric', 'non-parametric', 'AI'
    pathways = Column(JSON, nullable=False)  # List of integers (1-10) used in the fit
    model_description = Column(JSON, nullable=True)
    parameters = Column(JSON, nullable=True)
    fit_results = Column(JSON, nullable=True) # Fitted model, residuals, stats
    warnings = Column(JSON, nullable=True) # Any warnings generated during the fit
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    # JSONified FitResult (model, uncertainties, regparam, ...). Tens of MB per fit, so it is
    # deferred: load it explicitly with .options(undefer(Fit.data)) where it is needed.
    data = deferred(Column(JSON,nullable=True, default=None))
    
    dataset = relationship("Dataset", back_populates="fits")

    @property
    def n_warnings(self):
        return len(self.warnings) if self.warnings else 0



class Job(Base):
    __tablename__ = 'jobs'

    id = Column(Integer, primary_key=True)
    job_type = Column(String, nullable=False)  # dispatch key, e.g. "non-parametric_fit"
    page = Column(String, nullable=False)       # originating page_id
    label = Column(String, nullable=True)        # human-readable label shown in the drawer
    status = Column(String, nullable=False, default="queued")  # queued|running|done|error|cancelled
    params = Column(JSON, nullable=True)          # serialized fit kwargs
    result_data = deferred(Column(JSON, nullable=True))  # serialized fit result once done; deferred (large)
    message = Column(String, nullable=True)
    progress = Column(JSON, nullable=True)        # counts of finished fits, if the job runs several (see count_fits)
    error = Column(String, nullable=True)
    # Whether the result has been persisted as Fit row(s). No column default on purpose: rows
    # from before this column existed stay NULL and are treated as saved (they were auto-saved).
    saved = Column(Boolean, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Settings(Base):
    __tablename__ = 'settings'
    
    id = Column(Integer, primary_key=True)
    logs_url = Column(String, nullable=True, default=None)
    logs_api_key = Column(String, nullable=True,default=None)
    DeerLab_fit_options = Column(JSON, nullable=True, default={})
    DeerNet_model_path = Column(String, nullable=True, default=None)
    color_scheme = Column(String, nullable=True, default="light")
    ui_scale = Column(Float, nullable=True, default=1.0)
    plot_theme = Column(String, nullable=True, default="auto")
    auto_save_fits = Column(Boolean, nullable=True, default=False)
    max_cached_jobs = Column(Integer, nullable=True, default=DEFAULT_MAX_CACHED_JOBS)
    max_workers = Column(Integer, nullable=True)  # None: DEFAULT_MAX_WORKERS
    link_pathways = Column(Boolean, nullable=True)  # None: True, see link_pathways in deerlab_options
    distance_axes = Column(JSON, nullable=True)   # None: DEFAULT_DISTANCE_AXES
    
# Database setup
# db_path = 'sqlite:///deeranalysis.db'
# engine = create_engine(db_path)
# Session = sessionmaker(bind=engine)
engine = None
Session = None

def check_db_exists(folder=None):
    if folder:
        db_file = os.path.join(folder, 'deeranalysis.db')
        return os.path.exists(db_file)
    else:
        return os.path.exists('deeranalysis.db')
    
def update_schema():
    """Automatically add missing columns to existing tables"""
    inspector = inspect(engine)
    existing_table_names = inspector.get_table_names()
    
    Base.metadata.create_all(engine)  # safe — only creates missing tables

    with engine.connect() as conn:
        for table_name, table in Base.metadata.tables.items():
            if table_name not in existing_table_names:
                continue
                
            existing_columns = {col['name'] for col in inspector.get_columns(table_name)}
            
            for column in table.columns:
                if column.name not in existing_columns:
                    col_type = column.type.compile(engine.dialect)
                    default = f"DEFAULT {column.default.arg}" if column.default and not column.default.is_callable else ""
                    nullable = "NOT NULL" if not column.nullable else ""
                    
                    sql = f"ALTER TABLE {table_name} ADD COLUMN {column.name} {col_type} {nullable} {default}"
                    conn.execute(text(sql))
                    print(f"Added column: {table_name}.{column.name}")
        
        conn.commit()

def init_db(path=None):
    if path is None:
        db_file = 'deeranalysis.db'
    else:
        db_file = os.path.join(path, 'deeranalysis.db')
    global engine, Session
    engine = create_engine(f'sqlite:///{db_file}')
    Session = sessionmaker(bind=engine)
    Base.metadata.create_all(engine)
    update_schema()

def reset_db():
    global engine
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

def get_session():
    global Session
    if Session is None:
        return None
    return Session()

def get_database_usage():
    """Returns the size of the database file in bytes, as {"total", "saved", "jobs", "deleted"}.

    "deleted" is the empty space left by deleted entries, which SQLite reuses but does not give back.
    """
    session = get_session()
    page_size, pages, free_pages, jobs = (session.execute(text(query)).scalar() for query in (
        "PRAGMA page_size", "PRAGMA page_count", "PRAGMA freelist_count",
        "SELECT COALESCE(SUM(LENGTH(CAST(result_data AS BLOB))), 0) FROM jobs"))
    session.close()
    total, deleted = pages * page_size, free_pages * page_size
    return {"total": total, "saved": total - deleted - jobs, "jobs": jobs, "deleted": deleted}

def compact_db():
    """Rewrites the database file without the empty space left by deleted entries."""
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.execute(text("VACUUM"))

def get_appearance_settings():
    """Returns (color_scheme, ui_scale, plot_theme) from Settings, with defaults."""
    session = get_session()
    if session is None:
        return "light", 1.0, "auto"
    settings = session.query(Settings).first()
    if not settings:
        return "light", 1.0, "auto"
    return (
        (settings.color_scheme or "light"),
        (settings.ui_scale if settings.ui_scale is not None else 1.0),
        (settings.plot_theme or "auto"),
    )

def save_appearance_settings(color_scheme, ui_scale, plot_theme="auto"):
    session = get_session()
    if session is None:
        return
    settings = session.query(Settings).first()
    if not settings:
        settings = Settings()
    settings.color_scheme = color_scheme
    settings.ui_scale = ui_scale
    settings.plot_theme = plot_theme or "auto"
    session.add(settings)
    session.commit()

def get_job_settings():
    """Returns (auto_save_fits, max_cached_jobs, max_workers) from Settings, with defaults."""
    session = get_session()
    if session is None:
        return True, DEFAULT_MAX_CACHED_JOBS, DEFAULT_MAX_WORKERS
    settings = session.query(Settings).first()
    session.close()
    if not settings:
        return True, DEFAULT_MAX_CACHED_JOBS, DEFAULT_MAX_WORKERS
    auto_save = settings.auto_save_fits if settings.auto_save_fits is not None else True
    max_cached = settings.max_cached_jobs if settings.max_cached_jobs is not None else DEFAULT_MAX_CACHED_JOBS
    return bool(auto_save), int(max_cached), min(settings.max_workers or DEFAULT_MAX_WORKERS, CPU_CORES)

def save_job_settings(auto_save_fits, max_cached_jobs, max_workers=None):
    session = get_session()
    if session is None:
        return
    settings = session.query(Settings).first()
    if not settings:
        settings = Settings()
    settings.auto_save_fits = bool(auto_save_fits)
    settings.max_cached_jobs = int(max_cached_jobs)
    settings.max_workers = max_workers
    session.add(settings)
    session.commit()
    session.close()

def get_distance_axes():
    """Returns the settings of the distance axes, in the form of DEFAULT_DISTANCE_AXES."""
    session = get_session()
    if session is None:
        return DEFAULT_DISTANCE_AXES
    settings = session.query(Settings).first()
    session.close()
    return (settings and settings.distance_axes) or DEFAULT_DISTANCE_AXES

def get_link_pathways():
    """Returns whether equally likely pathways have the same amplitude by default."""
    session = get_session()
    if session is None:
        return True
    settings = session.query(Settings).first()
    session.close()
    return settings is None or settings.link_pathways is not False

def save_fit_settings(distance_axes, link_pathways=True):
    session = get_session()
    if session is None:
        return
    settings = session.query(Settings).first() or Settings()
    settings.distance_axes = distance_axes
    settings.link_pathways = link_pathways
    session.add(settings)
    session.commit()
    session.close()

def reset_settings():
    """Resets all settings to their defaults, except for the login of the logs API."""
    session = get_session()
    if session is None:
        return
    unset = {name: None for name in Settings.__table__.columns.keys() if name not in ("id", "logs_url", "logs_api_key")}
    session.query(Settings).update(unset)
    session.commit()
    session.close()

def delete_fits(fit_ids):
    """Delete fits, and their links to other fits and datasets, from the database."""
    fit_ids = list(fit_ids)
    session = get_session()
    try:
        # The links would otherwise stay, and be picked up by a later fit that gets the same id
        session.execute(fit_global_datasets.delete().where(fit_global_datasets.c.fit_id.in_(fit_ids)))
        session.execute(fit_siblings.delete().where(
            fit_siblings.c.fit_id.in_(fit_ids) | fit_siblings.c.sibling_fit_id.in_(fit_ids)))
        session.query(Fit).filter(Fit.id.in_(fit_ids)).delete(synchronize_session=False)
        session.commit()
    finally:
        session.close()


def check_delays(dataset):
    """Checks that for a given dataset, the entries in the delay column cover 
    the requirements. E.g. for 4p DEER we need tau1, tau2 and deadtime and for 
    5pDEER we need tau1, tau2, tau3 and deadtime."""

    if dataset.exp == '4pDEER':
        required_delays = ['tau1', 'tau2', 'deadtime']
    elif dataset.exp == '5pDEER':
        required_delays = ['tau1', 'tau2', 'tau3', 'deadtime']
    elif dataset.exp == '3pDEER':
        required_delays = ['tau1', 'deadtime']
    elif dataset.exp == 'RIDME':
        required_delays = ['tau1', 'tau2', 'deadtime']
    else:
        return True, []  # No specific requirements for unknown experiment types
    
    # Add any missing delays with default values (e.g. 0)
    missing_delays = []
    new_delays = dataset.delays.copy() if dataset.delays else {}
    for delay in required_delays:
        if delay not in dataset.delays:
            new_delays[delay] = 0
            missing_delays.append(delay)
    dataset.delays = new_delays
    print(f"Checked delays for dataset {dataset.id}: missing {missing_delays}")

