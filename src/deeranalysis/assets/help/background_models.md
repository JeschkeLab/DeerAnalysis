# Background models

The background $B(t)$ is the decay caused by dipolar interactions with spins on other molecules. It is multiplied with the signal of the distances within the molecule, and both are fitted at the same time.

**In most cases, use Hom. 3D.** It describes molecules that are evenly distributed in a frozen solution. Only use another model if there is a physical reason for it, or if Hom. 3D clearly does not fit.

## Physical models

These models depend on the amplitude $\lambda$ of each dipolar pathway, so they are also correct for signals with several pathways. $D$ is the dipolar constant. In the images, the observed spin is orange and the spins of other molecules are purple.

### Hom. 3D

![Spins distributed evenly in three dimensions](/assets/help/images/bg_hom3d.svg)

Spins that are homogeneously distributed in three dimensions:

$$B(t) = \exp\left(-\frac{8\pi^2}{9\sqrt{3}}\,\lambda\,c\,D\,\vert t\vert\right)$$

| Parameter | Description | Unit |
|---|---|---|
| `conc` | Spin concentration $c$ | μM |

### Hom. 3D - Excl. Vol.

![Spins distributed evenly outside of a sphere around the observed spin](/assets/help/images/bg_hom3dex.svg)

As Hom. 3D, but no other spin can be closer than the exclusion radius. Use it for large molecules, such as proteins, at high concentrations, where the decay close to the refocusing time is slower than expected.

| Parameter | Description | Unit |
|---|---|---|
| `conc` | Spin concentration | μM |
| `rex` | Exclusion radius | nm |

### Hom. Fractal Geom.

![Spins distributed evenly in a plane](/assets/help/images/bg_homfractal.svg)

Spins that are homogeneously distributed in a space of dimension $d$, which does not have to be a whole number:

$$B(t) = \exp\left(-\kappa_d\,\lambda\,c_d\,\vert D\,t\vert^{d/3}\right)$$

Use it if the molecules are not free in three dimensions. For example, $d$ is close to 2 for proteins in a flat membrane, as in the image.

| Parameter | Description | Unit |
|---|---|---|
| `fconc` | Fractal spin concentration $c_d$ | μmol/dmᵈ |
| `fdim` | Dimension $d$ | |

## Phenomenological models

These only describe the shape of the decay. They have no spin concentration, and do not depend on the pathway amplitudes: every selected pathway contributes the same decay. They are therefore best used with a single pathway.

| Model | Expression | Parameters |
|---|---|---|
| Exponential | $e^{-k\vert t\vert}$ | `decay` |
| Stretched Exponential | $e^{-k\vert t\vert^{s}}$ | `decay`, `stretch` |
| Sum of 2 Stretched Exp. | $w\,e^{-k_1\vert t\vert^{s_1}} + (1-w)\,e^{-k_2\vert t\vert^{s_2}}$ | `decay1`, `stretch1`, `weight1`, `decay2`, `stretch2` |
| Prod of 2 Stretched Exp. | $e^{-k_1\vert t\vert^{s_1}}\,e^{-k_2\vert t\vert^{s_2}}$ | `decay1`, `stretch1`, `decay2`, `stretch2` |
| Polynomial (1st to 3rd order) | $p_0 + p_1\vert t\vert + p_2\vert t\vert^2 + p_3\vert t\vert^3$ | `p0` to `p3` |

An exponential has the same shape as Hom. 3D, and a stretched exponential the same shape as Hom. Fractal Geom. with $s = d/3$.

## None

The signal is fitted without a background. This is only suitable if there are no interactions between molecules, or if the background has already been removed from the data.

## Common Pitfalls

- **Short traces.** If the trace ends before the dipolar oscillations have decayed, the background can't be told apart from long distances. The concentration is then uncertain, and broad peaks at long distances may be background.
- **Too flexible models.** The sums, products and polynomials can fit part of the dipolar signal itself. Check that the fitted background is a smooth decay, below the start of the signal.
- **Unrealistic values.** With a physical model, compare the fitted concentration with that of the sample. A large difference suggests aggregation, a wrong model or a trace that is too short.
