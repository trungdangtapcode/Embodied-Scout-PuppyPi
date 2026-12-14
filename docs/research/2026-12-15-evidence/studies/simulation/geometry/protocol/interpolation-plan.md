# Additional diagnostic only — before interpolation experiment

Hypothesis: a source-bound, monotone SDK-servo→geometric-knee calibration can
represent this relation more accurately than the manufacturer's cubic. This is
NOT approved for production, not manufacturer code, not a trained model, and
not physical linkage measurement. The geometric reference deliberately uses
requested foot coordinates and upstream Stanford IK; it cannot replace actual
actuator evidence, clipping/rejection or physical validation.

Call original scipy.interpolate.PchipInterpolator (pinned SciPy 1.15.3). Fit only
the original predeclared 162 fit poses; evaluate all original 161 held-out poses
and the unchanged SDK-delta gates (RMS 1 mm, maximum 2.5 mm). Group exact duplicate
abscissae only if corresponding reference values agree to 1e-10 rad; no averaging
conflicting labels. Disable extrapolation, require monotonic training values and
report out-of-domain requests as failures. Use the previously retained geometry
fit without retuning. Also report quantization/real pulse bounds separately;
a component pass cannot qualify the supported clipped-pulse pipeline.
