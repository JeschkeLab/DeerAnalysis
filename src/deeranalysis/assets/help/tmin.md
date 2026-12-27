# Start time (tmin)

![Pulse sequence of 4-pulse DEER, with the time axes of the experiment and of DeerLab](/assets/help/images/tmin.svg)

`tmin` is the delay $t$ at the first point of the trace. In 4-pulse DEER, this is the delay between the first refocusing pulse and the first position of the pump pulse.

It is needed because the time axis in the data file usually starts at zero, not at the true delay. DeerAnalysis adds `tmin` to it, so that the refocusing times can be calculated from the delays of the pulse sequence.

## The time axes

- **Experiment axis:** zero is the first measured point.
- **DeerLab axis:** zero is the end of the refocusing pulse. The maximum of the signal is at the refocusing time, which is $\tau_1$ for 4-pulse DEER. This axis is used for all fits and plots in this version.

Older versions of DeerAnalysis used a different axis, where zero is the maximum of the signal. Times from those versions are therefore shorter by the refocusing time.

## How to find it

1. **From the pulse program.** Look for the initial delay of the pump pulse. For Bruker files, DeerAnalysis tries to read it automatically.
2. **From the data.** Change `tmin` until the maximum of the signal is at the expected refocusing time:

| Experiment | Expected maximum |
|---|---|
| 4-pulse DEER, RIDME | $\tau_1$ |
| 5-pulse DEER | $\tau_3$ |

For example, if $\tau_1$ is 400 ns and the maximum is 280 ns after the first point, `tmin` is 120 ns.

## Common Pitfalls

- **Wrong delays.** A warning is shown if the maximum is more than 50 ns from its expected position. The cause can also be a wrong delay or experiment type, so check these before changing `tmin`.
- **Wrong units.** `tmin` and the delays are in nanoseconds, but the plots are in microseconds.
