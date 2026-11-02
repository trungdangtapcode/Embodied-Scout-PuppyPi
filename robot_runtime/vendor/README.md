# Unmodified Hiwonder VM description package

`puppy_description/` is copied byte-for-byte from the official PuppyPi ROS 1
virtual machine, not recreated from screenshots or a paper. Source acquisition,
archive identity and every retained file hash are in `provenance.json`.

The upstream `package.xml` declares BSD; its author/maintainer fields are TODO
and no separate license text was present in this extracted package. Those
limitations are preserved, not filled in with invented attribution. The project
makes no claim of ownership of the vendor meshes or description. Do not replace
or relicense the source silently.

The original launch, inertias, transmissions, PID settings and meshes remain
unchanged. The project deployment wrapper adds an explicitly authored virtual
camera/room and headless launch; it does not provide the missing Hiwonder gait
SDK. See `docs/34-hiwonder-simulation-integration.md` in the repository root.
