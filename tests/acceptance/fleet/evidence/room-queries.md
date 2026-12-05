# Fleet Room memory query scope and evidence

Use the built Scout console and the original Gazebo Fleet. Keep Drive
disarmed. Capture a real Alpha frame, upload two decoded reference
crops and record distinct operator-labelled sightings through Missions.

1. Ask for Orange's last sighting in Room memory. Verify the stored
   observation ID, displayed station and original evidence image.
2. Hold the actual response to a new question about Blue. While waiting,
   change the question form and open Orange's saved answer. Release
   Blue's response. Orange's selected answer must stay visible. Blue
   must remain a distinct saved query if the host executed it.
3. Ask both time-range questions about Orange. Check the actual capture
   provenance before interpreting the verdict. With relay estimates and
   no capture-time bounds, both answers must show Unknown. A point
   sighting cannot establish continuous presence. Check that the result
   displays which question it answers, and that an explicit draft
   change clears the previously displayed result. In a narrow Room
   pane the questions and date fields must each use the available row
   width at both browser sizes.
4. Download the selected Orange answer at 900 × 420. Compare its object,
   question, observation ID and image checksum with the recorded input.
   Switch to Bravo and back to Alpha to check that the saved queries
   stay scoped.

This charter uses the current rules over recorded observations. It
does not call Mind Palace, infer new locations or report learned
memory accuracy.

```bash
SCOUT_BUILD_GAZEBO_RUNTIME=1 bash tests/acceptance/fleet/run.sh room-queries
```

The December 5 hosted repeat `runs/acceptance-fleet-f93e6ba1dd27/` passed.
A delayed Blue query did not replace the saved Orange answer selected in
the browser. The exported Orange answer included the original evidence image
with its matching SHA-256. The two time-range queries returned Unknown with
`capture_time_or_visibility_unknown`. The saved answers stayed scoped to
Alpha after switching to Bravo and back. These results cover queries over
operator-labelled records. The catalog verified the deployment and teardown.
