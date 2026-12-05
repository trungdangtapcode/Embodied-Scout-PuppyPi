# Paused simulators still reserve Fleet resources

Run three real Gazebo and Hiwonder SDK pairs with a 20-CPU supervisor
admission budget. Pair separately with Admin and Scout, select Alpha
in Drive and leave it disarmed. Stop Bravo from Admin and verify its
original SDK zero receipt and stopped containers.

Pause only the test-owned Alpha Gazebo and SDK containers with Docker.
Verify their process states independently with Docker inspect. While
Alpha's camera is stale and Charlie continues publishing, try to start
Bravo. Alpha and Charlie still reserve capacity, so admitting Bravo
would require 30 CPUs. Admin must record a budget failure and leave
Bravo's containers stopped.

Request Stop for paused Alpha. Admin must preserve the maintenance
hold and show that zero and shutdown are unconfirmed. The containers
must still be paused. Charlie's original camera sequence must continue.
Try Start on Alpha itself while its services are paused. It must report the
blocked transition and leave the same containers and maintenance hold in place.

Stop Charlie normally, confirm its SDK zero and verify its containers
stopped. Retry Bravo while Alpha remains paused. Admin may now reserve
20 CPUs. Verify Bravo's new camera generation and correlated original
SDK zero receipt while it remains disarmed, and verify Alpha is still
paused. Release the injected pause during test teardown.

Retain the before and after Docker states, paired browser observations,
actual operation IDs, SDK receipts and screenshots. This charter does not
claim physical motion or use a replacement simulator.

The December 5 deployment `runs/acceptance-fleet-65438f63d2a0/` passed.
Alpha's paused SDK and Gazebo continued to occupy their reservation, so
Admin refused Bravo's Start until Charlie was stopped. Admin kept Alpha's
maintenance hold when its zero could not be confirmed. After Charlie's
zero and shutdown, Bravo started and published a fresh camera frame with
a new original SDK zero receipt. The matrix verified the outcome and the
owned teardown.
