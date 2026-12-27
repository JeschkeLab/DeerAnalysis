# Getting started with development of DeerAnalysis

## Requirements

- [Git](https://git-scm.com/)
- [uv](https://docs.astral.sh/uv/getting-started/installation/), which manages Python and the dependencies

DeerAnalysis needs Python 3.14. uv downloads it if it is not installed.

## Set up the project

```bash
git clone https://github.com/JeschkeLab/DeerAnalysis.git
cd DeerAnalysis
uv sync
```

This creates a virtual environment in `.venv` with DeerAnalysis, installed in editable mode, and all its dependencies.
`uv run <command>` runs a command in this environment, so it does not have to be activated.

<details>
<summary>Without uv</summary>

With Python 3.14 installed:

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .\.venv\Scripts\Activate.ps1
pip install -e .
```

Then leave out `uv run` from the commands below.
</details>

## Run the app

For development, run the Dash app and open the address it prints, usually <http://127.0.0.1:8050>, in a browser. It
reloads when the code changes.

```bash
uv run python src/deeranalysis/app.py
```

In VS Code, the launch configuration "Python: Dash" does the same with the debugger attached.

To run it in a desktop window, like the released app:

```bash
uv run python src/deeranalysis/main.py
```

Some features, such as the native dialog for saving figures, only work in the desktop window.

On first start, the app asks for a data folder (by default `~/DeerAnalysis`) and offers to download the DeerNet models.
The development version and an installed DeerAnalysis share this folder and its database.

## Run the tests

```bash
uv run pytest                                    # all tests, with coverage (about a minute)
uv run pytest --no-cov tests/test_autofit.py     # a single file
```

The GitHub workflows do not run the tests, so run them before opening a pull request.

## Use a local version of DeerLab or PyEPR

To develop DeerLab or PyEPR together with DeerAnalysis, install your local copy into the environment:

```bash
uv pip install -e ../DeerLab
uv pip install -e ../PyEPR
```

Then use `uv run --no-sync` instead of `uv run`, as uv otherwise reinstalls the released versions. `uv sync` goes back to
the released versions.

## Next steps

- [AGENTS.md](../../AGENTS.md) describes the structure of the code and its conventions. It is written for AI assistants,
  but is a useful overview for everyone.
- [build.md](build.md) explains how to build the desktop app.
- Add changes that users will notice to `[Unreleased]` in [CHANGELOG.md](../../CHANGELOG.md).
