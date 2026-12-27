# Multi-start fitting

In parametric fitting it is easy for a fit to get stuck in a local minimum, especially if the start values are far from the true parameters. The result then looks like a finished fit, although a better one exists. To avoid this, DeerAnalysis and DeerLab support multi-start fitting: the fit is repeated from several start values, and the one that describes the data best is kept.

## How it works

![Misfit against the value of a parameter, with five starts that end in different minima](/assets/help/images/multi_start.svg)

- **1 start (default):** the fit begins from the start values in the "Edit Dipolar Model" window.
- **More than 1 start:** the start values are spread evenly between the lower and upper bound of each parameter. All parameters move together: the first start has low values for every parameter, and the last has high values. Your own start values are then only used for parameters without finite bounds.

In the image, the filled circles are the starts and the open circles are where they end. Only some of them find the best fit.

The start values are not random, so repeating a fit with the same settings gives the same result.

## When to use it

- The model has many parameters, such as two or three Gaussians.
- The fit is clearly worse than a non-parametric fit of the same data.
- The result changes when you change the start values.

Try 5 to 10 starts first. The fitting time increases roughly in proportion to the number of starts.

## Common Pitfalls

- **Bounds that are too wide.** The starts are spread over the whole range, so with wide bounds only a few are close to a realistic value. Mean distances can go up to 20 nm by default. Narrow the bounds in the "Edit Dipolar Model" window to what is possible for your sample.
- **A good start value is not used.** If you already know roughly where the parameters should be, a single start from there can work better than several spread-out ones.
- **There is no guarantee.** Multi-start makes it more likely to find the best fit, but can still miss it. If the result changes with the number of starts, use more, or a simpler model.
- **It can't fix the wrong model.** If the residuals still have structure with many starts, try another distance model, background model or set of pathways.
