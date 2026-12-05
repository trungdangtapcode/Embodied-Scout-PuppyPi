# Gazebo room occlusion at contact

The operator reported seeing through walls and objects while driving Scout.
The original furnished room already loaded Gazebo collisions for its four
walls, the colored cubes and the originally acquired furniture. The scenes
also placed visible wall trim in front of the structural wall colliders.

## Counterexample and cause

Using the original Hiwonder QEMU backend in a separate Gazebo session, Chromium
held Forward towards the rear wall, the orange cube and the coffee table at
16 cm/s. The wall-facing frame exposed the world background and ground beyond
the wall while the measured body origin stayed inside the room. The orange
face disappeared and revealed the coffee table behind it. The body origin was
still short of the orange cube's front face. These observations distinguish
the camera leak from body traversal in the reproduced cases.

The authored camera was 12 mm ahead of the vendor camera link's front plane.
The original camera STL extends toward the scene by only about 0.13 mm along
that local axis. The 15 mm near clip advanced the first visible plane still
farther. At the wall, the pictured wainscot extended another 14.5 mm toward
the room compared with the structural wall collider. The older chassis
collision uses the raw triangulated vendor chassis and admits contact around
its open geometry. Gazebo determines the contacts and renders the camera
using the [SDFormat clipping planes](https://sdformat.org/spec/1.6/sensor/).

## Repair and regression

- Put each existing wall panel and skirting box into the Gazebo contact model
  using the same pose and dimensions as its visual.
- Move the camera origin to 0.5 mm forward of its link origin and set its
  near clip to 1 mm. Give the revised optical mount its own calibration ID.
  The Brown intrinsic calibration and native Gazebo RGB path stay in use.
- Use a solid Gazebo chassis collider derived from the exact local bounds of
  the pinned Hiwonder chassis STL. The vendor visual meshes, foot geometry,
  inertials and actual SDK/gait are retained. The solid chassis is an explicit
  simulation approximation that fills gaps in the original chassis mesh.
  The runtime records the box and the app identifies it in Source.

An intermediate candidate put the pinhole inside the camera housing and
produced black images. Its captures are preserved and that configuration
was replaced. A separate diagnostic that subscribed to the full Gazebo
contact topic observed an SDK timeout before contact. Its partial result is
also retained. Successful paired checks measured positions through measured
Gazebo model state and used unaltered camera images instead of collecting the
continuous contact stream.

The paired approach fixture used a Gazebo pose service once before each trial
to place a disarmed robot. After settling, the actual browser operator controls
drove the robot. The rear wall's front panel, orange cube, coffee table and
sofa remained visible at the end of actively held Forward. The final samples
were 13.3 cm or less from their starting X coordinate for the wall, cube and
table. The separate sofa approach began farther away and traveled 20.0 cm.
All four ended with zero ACK and without a locomotion fault. The reopened user
session uses the normal spawn pose. These are sampled Gazebo approaches and
occlusion checks. Physical body contact and arbitrary angles remain outside
the measured evidence.

The final bundle opened on port `18081` with the declared chassis collider
in its API. In three short browser holds on open floor, it advanced by
9.1–13.9 cm, acknowledged every Stop and returned to disarmed without an
SDK fault.

Before/after screenshots, on-disk camera and physical model receipts, approach
samples and the live deployment smoke test are under
`runs/2026-12-02-collision/`. The investigation used the acquired Gazebo
Classic 11.15.1 source in `.upstream/gazebo-calibration-11.15.1/`. The runtime
executes the installed Gazebo binary and ODE. Contact generation was inspected
in [ODEPhysics.cc at the pinned revision](https://github.com/gazebosim/gazebo-classic/blob/b22c6e15e52299865b31093b8feebc9ca19e26e8/gazebo/physics/ode/ODEPhysics.cc).
