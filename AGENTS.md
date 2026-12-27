# AGENTS.md

Guidance for AI coding assistants working in this repository.

## 1. Project Overview

DeerAnalysis 2026 is a major re-design and re-release of the classic DEER / dipolar-EPR
distance-analysis tool, originally released as a MATLAB GUI in 2004. The 2026 version is a
**Python + Dash/JavaScript desktop application** that extracts distance distributions P(r)
from Double-Electron-Electron-Resonance (DEER/PELDOR) data.

It wraps two fitting engines:

- **DeerLab** — Tikhonov-regularisation (non-parametric) and parametric fitting, plus global,
  population, and background-only fits, with multi-pathway support and a compactness criterion.
- **DeerNet** — neural-network-based fitting, run via ONNX Runtime.

**AutoFit** runs many DeerLab models and pathway combinations plus DeerNet on one dataset, and compares
the fits that describe it well.

On top of fitting, the app provides a dataset/fit **management and comparison** layer backed by a
local SQLite database. Fits run as background jobs and are checked for quality **warnings**.

- Developed by the Jeschke Lab (ETH Zürich) / UNIGE; author Hugo Karas.
- MIT licensed. The version is set in [pyproject.toml](pyproject.toml); user-facing changes are listed in
  [CHANGELOG.md](CHANGELOG.md).

## 2. Tech Stack & Key Dependencies

Exact version constraints are in [pyproject.toml](pyproject.toml).

- **Python 3.14** (`>=3.14,<3.15`), with `poetry-core` as the build backend.
- **Dash 4.x** multi-page app with:
  - `dash-mantine-components` (v2) — the primary UI toolkit (`dmc`).
  - `dash-bootstrap-components`, `dash-ag-grid`, `dash-iconify`, Plotly.
- **pywebview** — wraps the Dash server in a native desktop window (the shipped app).
- **DeerLab** (≥1.2) — fitting engine; **onnxruntime** — DeerNet inference.
- **SQLAlchemy** (>2.0) + SQLite — persistence.
- `diskcache`, `multiprocess`, `threadpoolctl` — background jobs and parallel fits.
- `xarray`, `numpy` (2.x), `scipy`, `pandas`, `h5py`, `quadprog` — scientific stack.
- `pyepr-esr`, `logs-py` — EPR file loading / lab data integration.
- `psutil` — system monitor page.

Primarily this is a **desktop application**; the Dash server can also be run in a browser for development.
The dash app is run inside a **pywebview** window in the shipped desktop app, which is built with **PyInstaller** (Mac/Win) or **Flatpak** (Linux).

## 3. Repository Layout

```
src/deeranalysis/
  app.py            # Dash app: MantineProvider AppShell, sidebar nav, global theme/scale callbacks
  main.py           # Desktop entrypoint: free port -> Dash in thread -> pywebview window + splash
  pages/            # One module per route (Dash use_pages)
  components/       # Reusable UI pieces & modals
  utils/            # Logic layer: DB, fitting engines, IO, options, figure builders
  parsers/          # Bruker + generic file parsers
  assets/           # CSS/JS (clientside callbacks), logos, favicon, splash, help/*.md
tests/              # pytest suite
.github/workflows/  # Build workflows: PR test build, beta, release
packaging/          # pyinstaller/*.spec (Mac/Win/Linux/1dir) + flatpak/
docsrc/dev/         # Developer docs (getting_started, build, flatpak_package)
build/  dist/       # PyInstaller outputs & distributables (generated)
```

### Pages (`src/deeranalysis/pages/`)
Datasets: `upload` (incl. batch and LOGS import), `datasets`, `dataset_detail`, `comparison`.
AutoFit: `autofit` (DeerLab and DeerNet).
DeerLab fitting: `nonparametric`, `parametric`, `global`, `population`, `background`, `fit_detail`.
DeerNet fitting: `deernet`.
App: `configuration`, `system_monitor`, `about`, `citation`, `not_found_404`.

Routes are registered by each page module (`use_pages=True`); the sidebar nav that links to them
is defined centrally in [app.py](src/deeranalysis/app.py).

### Components (`src/deeranalysis/components/`)
- `fit_page_components.py`, `fpc_global.py` — shared inputs, result tabs and overview cards of the
  single-dataset and the global/population fitting pages. Look here before writing new fit UI.
- `jobs_drawer.py` — job scheduler, jobs drawer and the per-page job panels.
- `dmc_theme.py` — all colours, sizes, plot layout and shared styles.
- `help_modal.py` — help buttons, showing `assets/help/<topic>.md`.
- `warnings.py` — display of fit warnings.
- `dataset_form.py`, `data_viewer.py`, `batch_import.py`, `logs_import_tab.py`, `metadata_table.py` —
  dataset import and viewing.
- `fits_table.py`, `autofit_results.py`, `model_edit_modal.py`, `download_modal.py`,
  `setup_modal_desktop.py` — tables of fits, AutoFit results, parameter editing, export, first-run setup.

### Utils (`src/deeranalysis/utils/`)
- `database.py` — SQLAlchemy models + session/init helpers (see Data Model below).
- `deerlab_normal.py` — non-parametric/parametric/background fitting, plus helpers like
  `apply_model_overrides`, `MNR_estimate`.
- `deerlab_global.py`, `deerlab_population.py` — global and population fits.
- `deernet.py` — DeerNet (ONNX) inference; the app uses `deernet2`.
- `autofit.py` — builds the AutoFit candidates, fits them in parallel and selects the good ones.
- `deerlab_fitwarnings.py` — fit warnings (`check_fit_results`); thresholds are class attributes.
- `job_dispatch.py` — `JOB_HANDLERS` (job type → fit function) and `save_fit_from_job`.
- `job_tracking.py` — create, update, list and prune `Job` rows.
- `deerlab_options.py` — `experiment_type_options` (pathways, delays, DeerLab model and DeerNet support per
  experiment), `distance_axis`, `link_pathways`, `build_model_data`, `fit_to_dict`, and the centralized
  Plotly figure builders (`plotly_deerlab`, `plotly_comparison`, `plotly_lcurve`, `plotly_goodness_of_fit`, `plotly_dipolar_spectrum`, `plotly_autofit`).
- `eprload.py`, `io.py`, `csv_loader.py`, `file_parser.py` — data loading/saving (incl. Bruker BES3T).
- `pulsespel_parser.py` — Bruker PulseSpel programs.
- `logs_plugin.py` — optional "logs" lab-data API integration.
- `desktop.py`, `figures.py` — desktop helpers and figure utilities.

## 4. Architecture & Data Model

### Runtime modes
- `sys.frozen` (PyInstaller) toggles `desktop_mode`. When frozen, bundled files are
  under `sys._MEIPASS`; in dev mode they resolve relative to the source tree.
- The desktop app runs Dash on a free local port in a background thread and points a pywebview
  window at it ([main.py](src/deeranalysis/main.py)). In dev mode you just run the Dash server and
  open it in a browser.
- Some behaviour keys off `DEERANALYSIS_PYWEBVIEW` (env var) / `window.DEERANALYSIS_PYWEBVIEW` (JS).

### User data directory
- Defaults to `~/DeerAnalysis`, configurable and persisted in `~/.deeranalysis/config.json`
  (`get_DeerAnalysis_directory()` in [components/setup_modal_desktop.py](src/deeranalysis/components/setup_modal_desktop.py)).
- Holds `deeranalysis.db`, the job cache `.job_cache/` and the downloaded `deernet/` models.
- **First run**: `first_time_setup()` checks for the DB; a setup modal prompts for the data
  directory and offers to download the DeerNet models.

### Persistence (SQLAlchemy / SQLite) — [database.py](src/deeranalysis/utils/database.py)
- `Dataset` — time axis `t`, real/imag signal `V`/`V_im`, boolean `mask`, experiment type,
  `delays`, `meta`, timestamps. One-to-many with `Fit`.
- `Fit` — belongs to a `Dataset`; `engine` (`DeerLab`/`DeerNet`), `fit_type`
  (`parametric`/`non-parametric`/`AI`), distance distribution (`r`, `P_model`, `PUncert`),
  time-domain `model`/`background`, `pathways`, goodness-of-fit, distance stats, `warnings`, and
  the fully serialized DeerLab `FitResult` in `data`.
- `Job` — a queued, running or finished fit: `job_type`, `page`, `status`, `params`, `progress`,
  `result_data`, and whether it is `saved` as `Fit` rows.
- Association tables: `fit_global_datasets` (global fits spanning multiple datasets) and
  `fit_siblings` (related fits). `Settings` stores the preferences from the
  configuration page (appearance, jobs, distance axes, linked pathways, LOGS login).
- Numeric arrays are stored in **JSON columns** — (de)serialize via the xarray helpers
  (`dataarray_from_database_entry` in `eprload.py`, re-exported by `utils`), not raw dict access.
- `Fit.data` and `Job.result_data` can be tens of MB, so they are **deferred**: load them with `undefer(...)`
  only where needed. `Dataset.fits` is lazy: use `selectinload` if it is read after the session closes.
- `update_schema()` runs at startup and only **adds** missing tables and columns. It does not rename, remove or
  convert them, so new columns should be nullable and handle `NULL` in rows from older versions.
- Delete fits with `delete_fits()`, which also removes their links in the association tables.

### Fit pipeline
1. The page's `queue_*` callback collects the options and calls `create_job(job_type, page, label, params)`.
2. The scheduler in [jobs_drawer.py](src/deeranalysis/components/jobs_drawer.py) assigns queued jobs to one of
   `MAX_CONCURRENT_JOBS` (2) slots. Each slot is a Dash background callback that runs in its own process.
3. The handler in `JOB_HANDLERS` loads the dataset, runs the fit (`utils/deerlab_*`, `deernet`, `autofit`), checks it
   for warnings and returns a JSON-serializable dict.
4. The result is stored on the `Job`, and saved as `Fit` rows automatically or by the user, depending on the settings.
   Only the last few unsaved results are kept.
5. The page loads the result and renders it with the `plotly_*` builders.

To add a type of fit, write the fit function in `utils/`, register a handler in `JOB_HANDLERS`, and add the page to
`PAGE_ROUTES` in `jobs_drawer.py`. If it does not produce one `Fit` per job, extend `save_fit_from_job` as well.

## 5. Development Workflow

### Setup
The project is managed with [uv](https://docs.astral.sh/uv/):
```bash
uv sync                            # creates .venv with Python 3.14 and all dependencies
```
See [docsrc/dev/getting_started.md](docsrc/dev/getting_started.md) for pip, and for using local DeerLab/PyEPR checkouts.

### Run the app (development)
- VS Code launch config **"Python: Dash"** runs `src/deeranalysis/app.py`
  (`app.run(debug=True)`), served in the browser.
- Or run it directly: `uv run python src/deeranalysis/app.py`.
- Run the full desktop shell (pywebview window): `uv run python src/deeranalysis/main.py`.

### Tests
```bash
uv run pytest
```
- Config lives in [pyproject.toml](pyproject.toml); `pytest` auto-runs coverage
  (`--cov=deeranalysis --cov-report=term-missing`).
- The full suite takes about a minute, as it runs real fits. While developing, run single files without coverage:
  `uv run pytest --no-cov tests/test_autofit.py`.
- It covers file loading and saving, all fit types, pathways, AutoFit, warnings, the job pipeline and some components.
- The workflows in `.github/workflows/` only build the app; they do not run the tests.

### Build / package
- PyInstaller specs are in `packaging/pyinstaller/` (`DeerAnalysis_MacOS.spec`, `_Win.spec`,
  `_Linux.spec`, `_1dir.spec`). PyInstaller is in the `build` dependency group, e.g.
  `uv run --group build pyinstaller --noconfirm packaging/pyinstaller/DeerAnalysis_MacOS.spec`.
- Linux is released as a Flatpak; `_Linux.spec` is an alternative. `_1dir.spec` does not work at the moment (wrong
  relative paths).
- Per-OS build steps, DMG creation, and Flatpak packaging are documented in
  [docsrc/dev/build.md](docsrc/dev/build.md) and `docsrc/dev/flatpak_package.md`.

## 6. Conventions & Patterns

- **Dash multi-page**: `use_pages=True`; each `pages/*.py` registers its own route. Add new pages
  there and wire the nav link in the `sidebar_content` list in [app.py](src/deeranalysis/app.py).
- **UI**: prefer Mantine (`dmc`) components. Color scheme, UI scale, and plot template are driven by
  `dcc.Store` + callbacks, synced to appearance settings persisted in the DB.
- **Styling** is centralised in [dmc_theme.py](src/deeranalysis/components/dmc_theme.py). Use its colour names
  (`brand`, `success`, `warning`, `danger`, `gray`) and `STYLES` instead of hard-coded colours or repeated styles.
- **Help texts**: add `assets/help/<topic>.md`, starting with a `# Title`, and open it with `help_button(topic)` or
  `with_help(component, topic)`.
- **Experiment-specific behaviour** belongs in `experiment_type_options`, not in the pages.
- **Plotting**: keep figure construction in the centralized `plotly_*` builders in
  `deerlab_options.py`. The `compact` Plotly template is registered in `app.py`; theme is
  resolved via `resolve_plot_template`.
- **Clientside callbacks** live in `assets/*.js` — e.g. mirroring the color scheme onto `<html>`,
  scientific-notation number inputs (`scinotation.js`), and figure download → native save dialog
  via the `/save-figure` Flask route registered in `main.py`.
- **Separation of concerns**: UI in `pages`/`components`; scientific, IO, and DB logic in
  `utils`/`parsers`. Fits always run as jobs, never directly in a page callback.
- **Changelog**: add user-facing changes to `[Unreleased]` in [CHANGELOG.md](CHANGELOG.md), written for users.

## 7. Domain Glossary

- **DEER / PELDOR** — the pulsed-EPR experiment producing the dipolar signal.
- **P(r)** — distance distribution, the primary result.
- **Background** — intermolecular contribution removed/fit before/with the form factor.
- **Experiment types** — single pathway, 3-, 4- and 5-pulse DEER, RIDME, SIFTER, DQC (see
  `experiment_type_options`). DeerNet supports only some of them (`deernet_experiments`).
- **Multi-pathway fitting** — modelling multiple dipolar pathways simultaneously. Pathway 1 is the main one.
- **Linked pathways** — equally likely pathways (2 and 3) sharing one amplitude, `lam23`.
- **Compactness criterion** — regularisation aid favouring compact distributions.
- **Regularisation vs. parametric vs. neural-net (DeerNet)** — the three fitting approaches.
- **MNR** — modulation-to-noise ratio (data quality metric, `MNR_estimate`).

## 8. Gotchas

- **DeerNet models are not shipped in the installed package** — they are downloaded on first run
  into the user data dir (`[data dir]/deernet/deernet_models`).
- **Frozen vs. dev paths** differ (`sys._MEIPASS`); don't hard-code asset/page paths. The Mac, Windows and
  Linux specs bundle `assets/`, `pages/` and `components/`; data files elsewhere must be added to each spec.
- **Jobs run in spawned processes** — they share no state with the app: `init_db()` must be called again (the slot
  worker does this), and `params` and results must be JSON-serializable (see `to_jsonable`).
- **Frozen child processes** re-launch `main.py`; the block at its top handles them and must stay before the other
  imports of the app, or the app opens new windows repeatedly.
- **Unused files are left out of the PyInstaller builds** — the specs filter `a.datas` and `a.binaries`. If a
  library works in development but not in the built app, check these filters.
- **JSON columns** require the (de)serialization helpers; don't treat stored arrays as plain lists.
- **Two rendering contexts** (browser dev vs. pywebview desktop) — features like the native
  figure-save bridge only exist in the desktop context.
- The git-ignored `deernet/nets/` directory, if present, contains many model files; avoid bulk-reading them.

## 9. Citation & Links

When using DeerAnalysis in published work, cite:

- **DeerLab** — Fábregas Ibáñez, Jeschke, Stoll. *Magn. Reson.* 1, 209–224 (2020).
  https://doi.org/10.5194/mr-1-209-2020
- **DeerNet** — Worswick, Spencer, Jeschke, Kuprov. *Science Advances* (2018).
  https://doi.org/10.1126/sciadv.aat5218

Repositories: [DeerAnalysis](https://github.com/JeschkeLab/DeerAnalysis) ·
[DeerLab](https://github.com/JeschkeLab/DeerLab)

## 10. Code Standards
- **Python**: PEP8, type hints, docstrings (Numpy style).
- Please write reusable functions in `utils/` rather than putting heavy logic in callbacks.
- Please write reusable UI components in `components/` rather than putting heavy layout in callbacks.
- Keep the number of functions and callbacks to a minimum, without too many private functions. The goal is to have a small number of well-defined entrypoints for each page, with the heavy lifting done in `utils/` and `components/`.
- Document each function and class with a docstring, including parameters and return values. Use Numpy style for consistency. **Be concise but clear**. Avoid unnecessary verbosity.
- Write concise but clear code.
- Add unit tests for new features. Use `pytest` and aim for high coverage. Tests should be located in the `tests/` directory and follow the naming convention `test_*.py`.
