# Distance models

A parametric fit describes the distance distribution $P(r)$ with a few parameters, instead of a value for each distance as in a non-parametric fit. This makes the fit more stable for noisy or short traces, but **it assumes that the distribution has the shape of the model**. If the model is wrong, the result can look precise and still be wrong.

It is best to start with a non-parametric fit, or AutoFit, and to choose a model that agrees with it.

## Which model to choose

| Situation | Model |
|---|---|
| One, two or three separate conformations | 1, 2 or 3 Gaussians |
| Short and broad distances, where the shape of the distribution near zero matters | 3D Rice |
| One peak with a flat top or long tails | Generalized Gaussian |
| One peak that is broader on one side | Skew Gaussian |
| Stiff chains, such as short DNA or rod-like polymers | Worm Chain |
| Stiff chains with flexible spin labels | Gaussian Worm Chain |
| Unfolded peptides and proteins | Random Coil |

## Gaussians

![Two Gaussian peaks and their sum](/assets/help/images/dd_gauss.svg)

A sum of one to three Gaussian peaks:

$$P(r) = \sum_i a_i\,\frac{1}{\sigma_i\sqrt{2\pi}}\exp\left(-\frac{(r-r_i)^2}{2\sigma_i^2}\right)$$

| Parameter | Description | Unit |
|---|---|---|
| `mean` | Mean distance $r_i$ | nm |
| `std` | Standard deviation $\sigma_i$ | nm |

With several peaks, the parameters are numbered (`mean1`, `std1`, `mean2`, ...). The fitted amplitudes $a_i$ give the fraction of each peak. The full width at half maximum of a peak is $2.355\,\sigma$.

## 3D Rice

![3D Rice distributions with a small and a large spread](/assets/help/images/dd_rice.svg)

The distribution of the distance between two points, if their relative position has a Gaussian spread in all three dimensions. Unlike a Gaussian, it is always zero at $r=0$. If the spread is much smaller than the distance, it is almost identical to a Gaussian.

| Parameter | Description | Unit |
|---|---|---|
| `location` | Distance between the average positions $\nu$. The mean distance is slightly longer | nm |
| `spread` | Spread in each dimension $\sigma$ | nm |

With several peaks, the parameters are numbered in the same way as for the Gaussians.

## Generalized Gaussian

![Generalized Gaussians with different shapes](/assets/help/images/dd_gengauss.svg)

A symmetric peak with an adjustable shape:

$$P(r) \propto \exp\left(-\left(\frac{\vert r-r_0\vert}{\sigma}\right)^{\beta}\right)$$

| Parameter | Description | Unit |
|---|---|---|
| `mean` | Mean distance $r_0$ | nm |
| `std` | Width $\sigma$ | nm |
| `beta` | Shape $\beta$. Above 2 the peak has a flatter top, and below 2 it is sharper with longer tails | |

For $\beta=2$ this is a Gaussian, but with a standard deviation of $\sigma/\sqrt{2}$. The width can therefore not be compared directly with `std` of the Gaussian model.

## Skew Gaussian

![Gaussians without skewness and with positive and negative skewness](/assets/help/images/dd_skewgauss.svg)

A Gaussian that is broader on one side:

$$P(r) \propto \exp\left(-\frac{(r-r_0)^2}{2\sigma^2}\right)\left(1+\mathrm{erf}\left(\alpha\,\frac{r-r_0}{\sqrt{2}\,\sigma}\right)\right)$$

| Parameter | Description | Unit |
|---|---|---|
| `center` | Centre $r_0$ | nm |
| `std` | Spread $\sigma$ | nm |
| `skew` | Skewness $\alpha$. The tail is at longer distances if it is positive, and at shorter distances if it is negative | |

The centre is only the mean distance if the skewness is zero.

## Worm Chain

![Worm chains of the same length with different stiffness](/assets/help/images/dd_wormchain.svg)

The end-to-end distance of a semi-flexible chain, close to the limit of a rigid rod. The distribution has a sharp edge near the contour length and a tail to shorter distances.

| Parameter | Description | Unit |
|---|---|---|
| `contour` | Contour length: the length of the fully stretched chain | nm |
| `persistence` | Persistence length: the stiffness of the chain | nm |

The model is only valid for stiff chains, where the persistence length is not much shorter than the contour length.

## Gaussian Worm Chain

![A worm chain with and without Gaussian broadening](/assets/help/images/dd_wormgauss.svg)

The Worm Chain model, broadened by a Gaussian to account for the flexibility of the spin labels. It has one additional parameter:

| Parameter | Description | Unit |
|---|---|---|
| `std` | Width of the Gaussian | nm |

## Random Coil

![Random coils with different numbers of residues](/assets/help/images/dd_randcoil.svg)

The end-to-end distance of an unfolded peptide or protein, without a preferred structure:

$$P(r) \propto r^2\exp\left(-\frac{3r^2}{2\langle r^2\rangle}\right)$$

The mean square distance $\langle r^2\rangle$ increases with the number of residues between the spin labels.

| Parameter | Description |
|---|---|
| `Nres` | Number of residues between the spin labels |
| `scaling`, `length` | Scaling exponent and segment length, which set how fast the distance increases with the number of residues |

These parameters can't be determined separately from a single distribution. Freeze `Nres` to the known number of residues.

## Common Pitfalls

- **Too many peaks.** More Gaussians always fit the data at least as well. Only add one if χ² and the residuals clearly improve, and compare the BIC values.
- **Local minima.** Models with several peaks can get stuck far from the best solution. Use multi-start fitting, or set better start values with **Edit Dipolar Model**.
- **Parameters at their limits.** If a fitted value is equal to its lower or upper bound, the model or the bounds are probably not suitable.
- **Distance range.** The peaks must be inside the selected distance range, otherwise they are cut off.
