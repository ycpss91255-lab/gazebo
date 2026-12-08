# Reproduce the R19 probes

Use Gazebo revision `2c474e8d9e441130d89fc3594db6c89cd23db82d` on core.cyc-nuc-003. Extract `git archive` of that revision into `~/r19-eval-codex/`. Put the files in this directory under its `evidence/` subdirectory. The checkout is mounted read-only for each probe.

On the host, from `~/r19-eval-codex/`, run the two builds concurrently in separate shells.

```sh
{ time docker build --no-cache --progress=plain --label owner=codex-r19-eval \
    -t r19-eval-codex:ros-free -f evidence/Dockerfile.ros-free .; } > ros-free-build.log 2>&1
```

```sh
{ time docker build --no-cache --progress=plain --label owner=codex-r19-eval \
    --target headless --build-arg TEST_TOOLS_IMAGE=scratch \
    --build-arg APT_MIRROR_UBUNTU=archive.ubuntu.com \
    -t r19-eval-codex:jazzy .; } > jazzy-build.log 2>&1
```

Extract the `just` executable to `evidence/just` using the version and checksum in the checkout's headless CI job. The executable is mounted as test tooling and excluded from both measured images. [Pinned tool setup](https://github.com/ycpss91255-lab/gazebo/blob/2c474e8d9e441130d89fc3594db6c89cd23db82d/.github/workflows/main.yaml#L91)

```sh
bash evidence/run-on-host.sh native > native.log 2>&1
bash evidence/run-on-host.sh bridge > cross-bridge.log 2>&1
docker image inspect --format '{{.Id}} {{.Size}} {{index .Config.Labels "owner"}}' \
    r19-eval-codex:ros-free r19-eval-codex:jazzy
docker image rm r19-eval-codex:ros-free r19-eval-codex:jazzy
```

Copy the trimmed results out before removing the scratch directory. The WebSocket proof sends the viewer protocol requests and checks the published wire message headers, scene content and distinct updates. Its coverage is at the transport boundary. It does not measure browser render FPS, mesh retrieval or visual fidelity.
