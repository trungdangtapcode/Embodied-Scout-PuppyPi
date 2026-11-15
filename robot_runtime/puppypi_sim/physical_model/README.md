# physical_model

Published-specification corrections applied on top of the unchanged Hiwonder
Gazebo model. The vendor URDF inertials are CAD mesh volume × 1000 kg/m³ and
its joint limits are 0.5 N·m / 2 rad/s.

| Profile | Meaning |
|---|---|
| `puppypi_published_specs_v1` (default) | Total mass 720 g; aluminium leg masses from the vendor CAD volumes; 2 g feet; HPS-0618SG limits scaled to 7.4 V (0.518 N·m, 15.38 rad/s); damping 0.0337 N·m·s/rad |
| `vendor_cad_v1` | Vendor model unchanged (comparison) |

Every value, its source and its confidence are listed in
`puppypi_published_specs_v1.json` and in `docs/71-simulation-physical-model.md`.
The profile is **not validated against the physical robot**.
