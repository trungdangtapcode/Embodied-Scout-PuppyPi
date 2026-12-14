# Fresh diagnostic evaluation — before execution

The original checkerboard split contains different poses with identical raw knee
angles (20 of 161 validation poses share a calibration abscissa). Keep that
result but do not call it an independent transmission holdout.

Evaluate the previously captured 211-point X=0 Z sweep without refitting.
Keep every request: out-of-calibration inputs fail explicitly, no extrapolation.
Report in-range results and exact/near training-abscissa overlaps separately.
Compare PCHIP and original cubic through the same original KDL/model and neutral
reference. A partial in-range pass never closes the original full gate or proves
accepted-pulse/physical accuracy. No supported code, geometry or thresholds change.
