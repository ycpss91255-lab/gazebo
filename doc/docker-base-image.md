# Docker base image accounts

The default `ubuntu:24.04` image starts as root with UID/GID
`0:0` and ships an `ubuntu` account and group with UID/GID `1000:1000`. The
headless CI job checks both facts against the upstream image before building
Gazebo. The check uses the reviewed image digest.

Gazebo builds `sys` directly from the Ubuntu image. When the requested build
UID/GID already exist, `sys` renames the matching account and group and moves
the account's home directory. For unused IDs it creates the account and group.
These lookups use the requested build IDs independently of the image's default
process identity.

Isaac records its upstream process UID/GID in a separate stage. Its `sys`
stage uses the recorded GID to grant access to Isaac Sim directories and
preserve supplementary group membership. In Gazebo the upstream process GID
is root and the filesystem setup has no dependency on it, so `sys` can use
the existing account lookups directly.
