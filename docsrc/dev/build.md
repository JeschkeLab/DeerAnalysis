# Building DeerAnalysis

The desktop app is built with [PyInstaller](https://pyinstaller.org/) on macOS and Windows, and as a Flatpak on Linux.
Each has to be built on its own operating system.

Set up the project first, see [getting_started.md](getting_started.md). Run all commands from the root of the repository.
PyInstaller is in the `build` dependency group of `pyproject.toml`, and `--group build` installs it when needed.

| System | Command | Result |
| --- | --- | --- |
| macOS | `uv run --group build pyinstaller --noconfirm packaging/pyinstaller/DeerAnalysis_MacOS.spec` | `dist/DeerAnalysis.app` |
| Windows | `uv run --group build pyinstaller --noconfirm packaging/pyinstaller/DeerAnalysis_Win.spec` | `dist/DeerAnalysis 2026.exe` |
| Linux | `./packaging/flatpak/build-bundle.sh` | `DeerAnalysis.flatpak` |

`uv build` is something else: it builds a Python package, not the desktop app.

The DeerNet models are not part of the builds. The app downloads them on first start.

## macOS

After building the app, create a DMG file to distribute it:

```bash
hdiutil create -volname "DeerAnalysis" -srcfolder dist/DeerAnalysis.app -ov -format UDZO dist/DeerAnalysis.dmg
```

## Linux

The Flatpak build does not use uv or PyInstaller. It needs `flatpak`, `flatpak-builder` and the GNOME runtime, see
[flatpak_package.md](flatpak_package.md).

Releases use the Flatpak. A single executable can be built with PyInstaller instead, which needs the GTK and WebKitGTK
system packages. On Ubuntu:

```bash
sudo apt install python3-dev gcc pkg-config libcairo2-dev libgirepository-2.0-dev gir1.2-gtk-4.0 \
    libwebkit2gtk-4.1-dev gir1.2-webkit2-4.1
uv sync --group build
uv pip install "pywebview[gtk]"
uv run --no-sync pyinstaller --noconfirm packaging/pyinstaller/DeerAnalysis_Linux.spec
```

The result is `dist/DeerAnalysis 2026`.

`DeerAnalysis_1dir.spec` currently does not work: its paths are relative to the root of the repository, but PyInstaller
looks for them relative to the spec file.

## Build with a local version of DeerLab or PyEPR

Builds use the released versions. To use local copies instead, for example on macOS:

```bash
uv sync --group build
uv pip install ../DeerLab ../PyEPR
uv run --no-sync pyinstaller --noconfirm packaging/pyinstaller/DeerAnalysis_MacOS.spec
```

## Without uv

```bash
source .venv/bin/activate   # Windows: .\.venv\Scripts\Activate.ps1
pip install -e . pyinstaller
pyinstaller --noconfirm packaging/pyinstaller/DeerAnalysis_MacOS.spec   # Windows: DeerAnalysis_Win.spec
```

## Releases

GitHub Actions builds the app for all three systems:

| Workflow | Runs on | Result |
| --- | --- | --- |
| `build-test.yml` | Pull requests | Test build for macOS and Windows |
| `build-beta.yml` | Pushes to `beta/**` | Draft pre-release |
| `build-release.yml` | Pushes to `release/**` | Draft release |

All of them can also be started manually on GitHub. The version comes from `pyproject.toml`, so update it, and
`CHANGELOG.md`, before pushing to a beta or release branch. The draft has to be published by hand on GitHub.
