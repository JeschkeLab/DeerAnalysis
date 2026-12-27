# Compactness

![Distance distributions of a short trace, fitted with and without compactness](/assets/help/images/compactness.svg)

Compactness is an additional criterion for fits without a distance model. It favours distance distributions that are concentrated around their mean, and suppresses signal far away from it.

It is mainly useful because the background and long distances both appear as a slow decay, so the data alone often can't separate them. Without compactness, part of the background can be fitted as distances, usually as a rise in $P(r)$ at the end of the distance axis. This also makes the modulation depth too large.

The image shows this for simulated data with a spin concentration of 50 μM. Both fits describe the data equally well, but without compactness the fitted concentration is 0 μM, and with compactness 49 μM.

## How it works

A non-parametric fit always uses a smoothness criterion (regularisation), which penalises sharp features in $P(r)$. Compactness adds a second penalty, which is proportional to the variance of the distribution:

$$\beta^2\int P(r)\,(r-\langle r\rangle)^2\,\mathrm{d}r$$

Here $\langle r\rangle$ is the mean distance. The weight $\beta$ is chosen automatically with the informational complexity criterion (ICC), between 0.005 and 0.2. The fit takes longer, as this weight has to be optimised too.

## When to use it

- **The trace is short** compared to the distances, so the background is poorly defined.
- **$P(r)$ rises at the end of the distance axis**, or has weak peaks at long distances that you don't expect.
- **The spin concentration or modulation depth is not plausible**, or has a very large uncertainty.

It is rarely needed if the background is clearly visible at the end of the trace.

Global fits can use it if all datasets share one distance distribution. Parametric models already restrict the shape of the distribution, so they don't need it.

## Common Pitfalls

- **It is an assumption about the sample.** Real distributions can be broad or have several well-separated peaks. Compactness can make these too narrow, or suppress a small population.
- **A clean distribution is not proof of a good fit.** Compare the fits with and without compactness. If a peak disappears but the residuals stay the same, the data doesn't determine that peak. If the residuals get worse, the penalty is too strong for this sample.
- **It doesn't replace a longer trace.** If the long distances matter, measure for longer if possible.

For details, see [Fábregas-Ibáñez et al., *J. Magn. Reson.* 2022](https://doi.org/10.1016/j.jmr.2022.107218).
