# Changelog

All notable changes to DeerAnalysis since version 2026.0. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Downloads for each version are on the
[releases page](https://github.com/JeschkeLab/DeerAnalysis/releases).

## [Unreleased]

### Added

- AutoFit page, which fits a dataset with non-parametric and Gaussian models and every sensible combination of pathways, and
  with DeerNet, and compares the fits that describe the data well. Each of them can be expanded to show all its results.
- Setting for the number of CPU cores used by AutoFit and bootstrapping, on the configuration page. The default is half
  of the cores.
- Settings for the distance axis of single-dataset and of global fits, on the configuration page. Each can have a fixed
  step or a fixed number of points.
- The configuration page shows the size of the database, and how much of it is empty space left by deleted items.
  This space can be removed with the "Compact database" button.
- The pathways offered on the fitting pages now depend on the experiment type of the selected datasets.
- Pathway 5 is selected automatically for 5-pulse DEER, with a warning if it is deselected.
- Pathway selection for background-only fits.
- Several fits of a dataset can be selected and deleted at once, on the datasets and dataset detail pages.
- Help for the dipolar pathways, background models, distance models, compactness, multi-start fitting and
  the start time `tmin` of a dataset.

### Changed

- The app now has a light orange colour scheme.
- By default, only the last 5 unsaved job results are kept instead of 20. A number that was saved before is kept.
- Background-only fits now use the pathways and refocusing times of the experiment. Previously, they always used a
  single pathway refocusing at time zero ([#44]).
- Pathways 2 and 3 of 4-pulse and 5-pulse DEER, RIDME and DQC now have the same amplitude when both are selected, as they
  are equally likely. This can be turned off on the configuration page.
- DeerLab fits now use distance steps of 0.025 nm, and 0.05 nm for global and population fits. Previously, the distance
  range was usually divided into 100 points.
- The metadata of a dataset is now shown with clear names and units, and pulse programs can be read, expanded and copied,
  both when importing and on the dataset pages. CSV files show their metadata too when importing.
- The desktop app starts much faster after its first launch, and is smaller.
- DeerLab 1.2 or later is now required.

### Fixed

- The Gaussian worm chain model fitting a single Gaussian instead.
- Parametric fits without a background using a homogeneous 3D background instead. This option is removed from the
  background page, where it had the same problem.
- Global and population fits failing for 5-pulse DEER and DQC datasets.
- Global and population fits failing for some combinations of experiments, such as 4-pulse and 5-pulse DEER.
- The model edit window failing for SIFTER, and leaving out the higher pathways of RIDME and DQC.
- Saved parameter edits being ignored when reopening the model edit window on the background page.
- Parameter edits from one background-only fit carrying over into later fits.
- Fits with frozen parameters failing when checked for warnings.
- The fit detail page failing to open for background-only fits, parametric fits, fits with a fixed regularisation
  parameter, and fits from versions without fit warnings.
- Automatic fit names not updating on the background page.
- The compactness switch having no effect on global fits.
- Edit windows of the batch import opening again when more files are added.
- Global fits ignoring a fixed regularisation parameter.
- The open and download buttons in the tables of datasets and fits using the wrong row after sorting or filtering.
- Deleted global and population fits leaving links behind, which a later fit could pick up.
- The "Reset to Defaults" button on the configuration page doing nothing.
- Missing χ² values and χ² warnings for DeerNet fits.
- DeerNet fits ignoring the mask of a dataset.
- The DeerNet page accepting 3-pulse DEER, which DeerNet does not support, and refusing RIDME, which it does.
- Missing χ² values and fit quality warnings for non-parametric, parametric and background-only fits of datasets
  without a mask.

## [2026.1.0b2] - 2026-10-22 (beta)

### Fixed

- The app repeatedly opening new windows on macOS and Linux ([#42]).

## [2026.1.0b1] - 2026-10-12 (beta)

### Added

- Fit warnings, which point out problems with the quality of a fit or its parameters. They are shown on the fitting,
  fit detail and comparison pages.
- Batch upload of many files at once.
- Bruker files can be uploaded in parts.
- Bootstrapped uncertainties.
- Job queue: fits run in the background, up to two at a time, and can be followed or cancelled from the jobs drawer.
- Suggested fit names, and a warning if a name is already used for the same dataset.
- Help buttons on the fitting pages. Some are still missing their text.

### Changed

- The LOGS import is now a tab on the upload page.
- The interface is more responsive, especially with larger databases.
- Python 3.14 is now required when installing from source ([#34]).

## [2026.0.3] - 2026-09-10

### Added

- Datasets without a fit can be plotted on the comparison page.

### Changed

- The minimum distance is now 1.25 nm.

### Fixed

- RIDME, DQC and other experiments failing to fit because of an error in the interpulse delays.
- The dataset search button on the comparison page.
- Links to the DeerLab documentation in the model edit window.
- Various typos.

## [2026.0.2] - 2026-06-05

### Added

- Plots can be saved as SVG or PNG from the plot toolbar ([#28]).
- Dipolar spectrum (Pake pattern) plots ([#27]).
- 2D datasets can be uploaded. They are summed along the Y-axis on import ([#26]).
- `.txt` and `.dat` files can be uploaded, as well as CSV.

### Changed

- The upload page is more responsive.

### Fixed

- Datasets can now be uploaded even if some of their parameters cannot be read ([#25]).
- DQC datasets not uploading properly ([#29]).
- CSV export of non-parametric fits ([#31]).
- Very large numbers not working in the model edit window, which prevented fits with fractal backgrounds ([#30]).

## [2026.0.1] - 2026-06-03

### Fixed

- The background not being shown correctly on the fit detail page.
- Saving global fits.
- The scaling of the background in global fits.
- The name of the R² statistic for DeerNet fits.
- Plotting of backgrounds.

## [2026.0] - 2026-06-01

First full release of DeerAnalysis 2026.

### Added

- A page for background-only fits.
- Linux version, distributed as a Flatpak ([#20]).
- More advanced options for choosing the regularisation parameter.

### Changed

- Up to five datasets can now be compared at once.
- The DeerNet models are now downloaded from GitHub Releases.

[Unreleased]: https://github.com/JeschkeLab/DeerAnalysis/compare/44b09df...develop
[2026.1.0b2]: https://github.com/JeschkeLab/DeerAnalysis/releases/tag/v2026.1.0b2
[2026.1.0b1]: https://github.com/JeschkeLab/DeerAnalysis/releases/tag/v2026.1.0b1
[2026.0.3]: https://github.com/JeschkeLab/DeerAnalysis/releases/tag/v2026.0.3
[2026.0.2]: https://github.com/JeschkeLab/DeerAnalysis/releases/tag/v2026.0.2
[2026.0.1]: https://github.com/JeschkeLab/DeerAnalysis/releases/tag/V2026.0.1
[2026.0]: https://github.com/JeschkeLab/DeerAnalysis/releases/tag/V2026.0
[#20]: https://github.com/JeschkeLab/DeerAnalysis/issues/20
[#25]: https://github.com/JeschkeLab/DeerAnalysis/issues/25
[#26]: https://github.com/JeschkeLab/DeerAnalysis/issues/26
[#27]: https://github.com/JeschkeLab/DeerAnalysis/issues/27
[#28]: https://github.com/JeschkeLab/DeerAnalysis/issues/28
[#29]: https://github.com/JeschkeLab/DeerAnalysis/issues/29
[#30]: https://github.com/JeschkeLab/DeerAnalysis/issues/30
[#31]: https://github.com/JeschkeLab/DeerAnalysis/issues/31
[#34]: https://github.com/JeschkeLab/DeerAnalysis/issues/34
[#42]: https://github.com/JeschkeLab/DeerAnalysis/issues/42
[#44]: https://github.com/JeschkeLab/DeerAnalysis/issues/44
