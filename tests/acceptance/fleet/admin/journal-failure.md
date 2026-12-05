# Simulator operation journal write failure

Start the hosted Fleet with three independent Gazebo and Hiwonder SDK pairs.
Pair with Admin and Scout, select Bravo in Scout and check that Drive is
available but disarmed. Record Alpha's and Charlie's camera frame IDs.

1. Stop Bravo in Admin. Wait for the SDK zero receipt to reach the operation
   journal and pause the test-owned Compose client while it is stopping Bravo.
2. Move the journal aside and put a directory at its old path, temporarily
   preventing atomic journal replacement. Resume Compose and wait for both Bravo
   services to stop. Verify that Admin identifies the journal failure, disables
   lifecycle actions and leaves Scout Drive locked. Alpha and Charlie must still
   publish fresh frames through Scout. A direct Admin lifecycle request should
   return the same actionable fault.
3. Restore the original journal. Verify that Admin preserves the zero receipt
   and reports an interrupted operation. Start Bravo explicitly. Verify fresh
   camera evidence, a new correlated SDK zero receipt and a disarmed Drive.

Save the responses, retained journal state and Admin screenshots. The injected
filesystem fault only affects the disposable acceptance deployment. This journey
does not run physical hardware or measure robot motion.
