# Independent operators under fleet handoff

Host three Gazebo robots driven by the original Hiwonder SDK. Pair two
separate Chromium processes to the same operator URL. Keep one selection,
generation, and set of observed frames per browser. Use the actual Fleet
picker and Drive controls. Record the original selection responses before
navigation and forward them unchanged. Introduce no network delays.

1. Operator A selects Alpha, arms, holds Forward until the original SDK and
   Gazebo pose both show movement, then releases and presses STOP. Save the
   confirmed zero and leave A on Alpha.
2. Operator B selects Alpha and explicitly arms it after A's acknowledgement.
   Hold Forward while A opens Source and then selects Bravo. Inspect both operators' actual
   routes, camera source and control state. Bravo must be available for
   explicit Arm. B must retain its existing Alpha authority without any
   new zero request from A's handoff. Release and Stop B's input.
3. Walk both browsers across different robot sequences several times,
   including revisiting the same robot from both browsers, ordinary
   keyboard reload and a browser left open on another robot. Record the
   actual painted frame identity and both server-owned selections on
   each step. Drive stays disarmed in both browsers during this walk.
4. Select Bravo in A and Alpha in B. Drive both at once and measure each
   robot's own forward displacement, live command and original SDK counter.
   Release and press STOP on Bravo while Alpha's input remains held. Require
   a fresh Bravo zero acknowledgement, continued Alpha motion with no new
   Alpha stop request, and an advancing, idle Charlie camera. Release and
   press STOP on Alpha before continuing.
5. Have B drive Alpha again while A explicitly presses the global STOP on
   Alpha. Check the actual zero acknowledgement and that B remains disarmed.
6. Sign A out through Settings and verify its scoped API requires pairing
   while B still sees the current camera on the same session. Check
   resources scoped to this run after teardown.

Preserve the first divergent state, including the previous STOP trace and
new ownership. A verified stop from one operator must not cancel an
independent operator's already accepted input.
