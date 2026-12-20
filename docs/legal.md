# Copyright, provenance, and redistribution

This repository is a research/engineering project for running Apple's XNU
kernel and an iOS 16 root filesystem on a Xiaomi Redmi 5A (`riva`). It contains
only source code, patches, tests, build scripts, and documentation.

It does **not** contain and should not be used to redistribute:

- Apple iOS binaries, frameworks, libraries, dyld caches, or other Apple code;
- iOS root filesystems, `.dmg`/`.ipsw`/`.img` images, or extraction outputs;
- device firmware, modem/ADSP blobs, vendor binaries or vendor images;
- device dumps containing serial numbers, IMEI/MEID, calibration, or personal
  data;
- Apple/vendor screenshots, artwork, fonts, or other copyrighted assets.

Builders must obtain their own copies of Apple and vendor software from lawful
sources and comply with the applicable licenses. The patches and scripts here
are for interoperability/research and do not grant any rights to third-party
files.

`.gitignore` blocks common binary, image, firmware, and device-capture patterns.
The repository history was checked for tracked binaries; no Apple binaries,
rootfs images, firmware blobs, or device dumps are tracked.

If you believe any content here infringes a copyright, please open an issue and
it will be removed.
