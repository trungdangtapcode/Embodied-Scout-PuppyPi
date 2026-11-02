# Furnished room asset attribution

These are actual unmodified upstream models/textures, not generated images.
`provenance.json` pins repositories, revisions, original paths and every copied
file's SHA256. Startup checks these bytes and fails on absence/corruption.

- **Amazon.com, Inc. or its affiliates**, AWS RoboMaker Small House World,
  [source](https://github.com/aws-robotics/aws-robomaker-small-house-world/tree/dd44be6205b2e6577bf641300dacc1699cb2ca81).
  SofaC, CoffeeTable, Vase, RoomWindow: original SDF, DAE and textures.
  FloorB: original wood texture only. Original permission notice is retained
  in `licenses/AWS-LICENSE`. The repository is archived; only static assets
  are reused, not its application stack or service.
- **Nathan Koenig / OSRF**, Gazebo model database,
  [source](https://github.com/osrf/gazebo_models/tree/8163eb4b5e7e21985c6591d1c0bfb56468c0093f/bookshelf).
  Original bookshelf SDF versions and metadata, **CC BY 3.0**;
  original notice retained in `licenses/OSRF-LICENSE`.
  Its wood material comes from the installed Gazebo distribution.

Project-owned changes are separate: `../../scenes/furnished_room_v1.world`
places these models, forces static furniture (as the upstream README recommends),
and authors the room shell, colored blocks, books and wall art. The separate
floor OGRE material tiles the original AWS texture over a visual-only overlay;
the unchanged Gazebo ground plane still owns floor contacts. No upstream mesh,
texture, model configuration or license bytes are edited. Static furniture
collision is simulated; furniture manipulation/inertia quality is not qualified.

The world is an authored test environment, not a scanned room, an official
Hiwonder scene or a model-generated world. Gazebo/OGRE renders the sensor pixels.
No AI, object identity or physical accuracy certificate is inherited.
