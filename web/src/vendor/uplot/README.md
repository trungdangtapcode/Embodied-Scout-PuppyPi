# Original uPlot source

Source: https://github.com/leeoniya/uPlot
Revision: `e9066c18f29593bf60e7b635fe08d271b434b42d` (metadata 1.6.32).
License: MIT; complete license retained in `LICENSE`.

`uPlot.esm.js` and `uPlot.min.css` are byte-for-byte original dist files.
`uPlot.esm.d.ts` is the author's `dist/uPlot.d.ts`, renamed to accompany the ESM
module. One declaration-only syntax repair changes the reserved tuple label
`enum` to `values` on the `PathBuilderDiscreteValues` type. The original label
fails TypeScript 7 parsing even with skipLibCheck. No runtime/source algorithm,
preprocessing, data or scoring code was changed. Original source and declaration
remain in `.upstream/telemetry-uplot`; acquisition and hashes are recorded in the
Telemetry Console execution manifest. Prettier excludes these upstream files.

Project-owned lifecycle, resize, shared cursor, original drag zoom, touch cursor
and data-admission glue live in `../../TelemetryPlot.tsx` and
`../../useTelemetrySession.ts`. Touch cursor is not a claim of qualified pinch
zoom or physical Android acceptance. The original author's touch-zoom example
was inspected but its gesture algorithm was not copied/reimplemented here.
