# Dipolar pathways

![A 4-pulse DEER signal with one and with four pathways](/assets/help/images/pw_signal.svg)

A pulsed dipolar experiment does not measure a single dipolar signal. Pulses never excite the spins perfectly, so several combinations of flipped and unflipped spins contribute to the echo. Each combination is a **dipolar pathway**, with two properties:

- **Refocusing time** $t_{\mathrm{ref},k}$: the time at which the dipolar evolution of the pathway is refocused, so that its signal has a maximum. It is set by the delays of the pulse sequence.
- **Amplitude** $\lambda_k$: the fraction of the signal that comes from this pathway.

All selected pathways share the same distance distribution $P(r)$, but each has its own shift in time and contributes its own background $B$:

$$V(t) = V_0\left(\Lambda_0 + \sum_k \lambda_k \int K(\delta_k(t-t_{\mathrm{ref},k}),r)\,P(r)\,\mathrm{d}r\right)\prod_k B(\delta_k(t-t_{\mathrm{ref},k}),\lambda_k)$$

Here $\Lambda_0$ is the unmodulated part of the signal, $K$ is the dipolar kernel, and the harmonic $\delta_k$ is 1 except where noted below.

## Pathways of each experiment

![Pulse sequence of 4-pulse DEER, and the signal of each of its pathways](/assets/help/images/pw_4pdeer.svg)
![Pulse sequence of 5-pulse DEER, and the signal of each of its pathways](/assets/help/images/pw_5pdeer.svg)

The pathways that can be selected depend on the experiment type of the dataset. The refocusing times are calculated from its delays:

| Experiment | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Single Pathway | fitted | | | | |
| 3-pulse DEER | $\tau_1$ | $0$ | | | |
| 4-pulse DEER | $\tau_1$ | $\tau_1+\tau_2$ | $0$ | $\tau_2$ | |
| 5-pulse DEER | $\tau_3$ | $\tau_1-\tau_3$ | $\tau_2+\tau_3$ | $\tau_1+\tau_2-\tau_3$ | $\tau_1$ |
| RIDME | $\tau_1$ | $\tau_1+\tau_2$ | $0$ | $\tau_2$ | |
| SIFTER | $\tau_2-\tau_1$ | $2\tau_2$ * | $-2\tau_1$ * | | |
| DQC | $\tau_2-\tau_1$ | $2\tau_2$ * | $-2\tau_1$ * | | |

\* These pathways have a harmonic of $\delta_k = 1/2$.

The images show the pulse sequences of 4-pulse and 5-pulse DEER, with the pump pulses in orange, and the signal of each pathway below. The amplitudes of the weaker pathways are exaggerated.

5-pulse DEER is the forward version of the experiment. The fit can move each refocusing time slightly around its calculated value, to allow for the length of the pulses.

## Choosing the pathways

![Fits of 5-pulse DEER data with and without pathway 5, and their residuals](/assets/help/images/pw_missing.svg)

1. **Always include pathway 1.** This is the main signal, and is often enough for 4-pulse DEER.
2. **For 5-pulse DEER, also include pathway 5.** It is selected automatically, as it is rarely negligible.
3. **Add other pathways if the data needs them.** Look for features that a fit with fewer pathways can't describe, such as a rise at the start or end of the trace, or structured residuals near one of the refocusing times. In the image, the fit without pathway 5 misses the second maximum.
4. **Check that they are worth it.** An additional pathway should clearly improve the fit, and its amplitude should be larger than its uncertainty.

The AutoFit page does this comparison automatically.

## Linked pathways

In 4-pulse and 5-pulse DEER, RIDME and DQC, pathways 2 and 3 are equally likely. If both are selected they share a single amplitude, `lam23`, which makes the fit more stable. This can be turned off on the configuration page.

## Parameter names

| Selected pathways | Amplitude | Refocusing time |
|---|---|---|
| Only one | `mod` (modulation depth) | `reftime` |
| Several | `lam1`, `lam2`, ... | `reftime1`, `reftime2`, ... |

## Common Pitfalls

- **Wrong delays or start time.** The refocusing times are only correct if the delays and `tmin` of the dataset are correct. If the maximum of the data is not at the refocusing time of pathway 1, check these first.
- **Too many pathways.** A weak pathway can start to describe noise or background, which makes the distance distribution less reliable.
- **Too few pathways.** A missing pathway is often compensated by false peaks in the distance distribution, usually at long distances.
