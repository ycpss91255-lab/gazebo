# Cross-host isolation

Gazebo Transport defaults to loopback (`GZ_IP=<loopback>`), and
ROS 2 discovery defaults to `LOCALHOST`. The checkout also supplies a
reserved ROS domain and a Gazebo partition derived from the checkout path
and machine ID. Starting a container fills in any missing settings in
`.env.local`.

To share ROS 2 traffic across hosts, set the same `ROS_DOMAIN_ID` and
`ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET` on each participant. To share Gazebo
Transport traffic, set the same `GZ_PARTITION` and set `GZ_IP` to each
participant's own LAN IPv4 address. Set each participant's `GZ_RELAY` to
the other host's LAN IPv4 address. On both hosts, set
`GZ_DISCOVERY_MSG_PORT=11317` and `GZ_DISCOVERY_SRV_PORT=11318`. The relay
addresses intermittent LAN multicast discovery, and the dedicated UDP
ports separate the session's discovery from processes using the default
ports. Recreate the containers after editing `.env.local`.

## 2027-01-01 — After the ROS I/O split (#109)

**Three consecutive pairs passed** on cyc-nuc-001 (A) and cyc-nuc-003 (B).
Both built headless from Gazebo `064905f754688b18040e6aea8936610fbb81f6d5`
with the #109 probe changes. Both pulled `gazebo_ros_io-sidecar:v0.1.0-rc2`
at `sha256:862ef93eab1828bdb4c2986dc7725366b1477e5924071ed429e9aa0ce0e1e0a4`.

Each phase forced ROS domain 197 and the same Gazebo partition on both
hosts (`gazebo-cross-host-<pair>-<phase>-2031854`). All 12 observations
received both local payloads. The two peer columns apply to **each
direction**. Neither host discovered or received peer traffic by default.
With subnet discovery and reciprocal relays, both hosts discovered the
peer publishers and received the peer payloads.

| Pair | Phase | cyc-nuc-001 listen (s) | cyc-nuc-003 listen (s) | Peer ROS discovery / payload | Peer Gazebo discovery / payload |
| ---: | --- | ---: | ---: | --- | --- |
| 1 | default | 21.68 | 21.26 | No / No | No / No |
| 1 | opt-in | 20.02 | 20.02 | Yes / Yes | Yes / Yes |
| 2 | default | 21.67 | 21.29 | No / No | No / No |
| 2 | opt-in | 20.05 | 20.06 | Yes / Yes | Yes / Yes |
| 3 | default | 21.77 | 21.35 | No / No | No / No |
| 3 | opt-in | 20.08 | 20.17 | Yes / Yes | Yes / Yes |

[Controller attempt 4](evidence/cross-host-isolation/rc2-two-host.txt)
ran all six phases without interruption. Fast DDS reported missing
shared memory during the default phases with `--ipc=none`. ROS delivery
still passed. Each pair ended with zero owned project containers on
both hosts.

[Attempts 1–3](evidence/cross-host-isolation/rc2-setup.txt) stopped before
traffic measurements. The first failed on an unmapped helper UID, the
second on a group name containing whitespace, and the third on the stale
generated environment from attempt 2. Removing that file let setup apply
the corrected group handling on a clean start.

## 2026-12-08 — Before the ROS I/O split (#60)

Three consecutive default/opt-in pairs passed. The default phase kept ROS
and Gazebo discovery and payloads local in both directions, even with the
same ROS domain and Gazebo partition. The opt-in used reciprocal Gazebo
discovery relays. Both hosts observed peer ROS and Gazebo discovery and
received peer payloads. Every probe received its own ROS and Gazebo payloads.
The partition suffix `-41` is the shell process ID of the probe controller.

| Run | Phase | Observer | ROS domain | Gazebo partition | ROS discovery | GZ_IP | Listen (s) | Peer ROS discovery / payload | Peer Gazebo discovery / payload |
| --- | --- | --- | ---: | --- | --- | --- | ---: | --- | --- |
| 1 | default | cyc-nuc-001 | 197 | `gazebo-cross-host-1-default-41` | LOCALHOST | `<loopback>` | 22.25 | No / No | No / No |
| 1 | default | cyc-nuc-003 | 197 | `gazebo-cross-host-1-default-41` | LOCALHOST | `<loopback>` | 21.59 | No / No | No / No |
| 1 | opt-in | cyc-nuc-001 | 197 | `gazebo-cross-host-1-opt-in-41` | SUBNET | `<LAN-IPv4-A>` | 20.07 | Yes / Yes | Yes / Yes |
| 1 | opt-in | cyc-nuc-003 | 197 | `gazebo-cross-host-1-opt-in-41` | SUBNET | `<LAN-IPv4-B>` | 20.09 | Yes / Yes | Yes / Yes |
| 2 | default | cyc-nuc-001 | 197 | `gazebo-cross-host-2-default-41` | LOCALHOST | `<loopback>` | 21.51 | No / No | No / No |
| 2 | default | cyc-nuc-003 | 197 | `gazebo-cross-host-2-default-41` | LOCALHOST | `<loopback>` | 21.37 | No / No | No / No |
| 2 | opt-in | cyc-nuc-001 | 197 | `gazebo-cross-host-2-opt-in-41` | SUBNET | `<LAN-IPv4-A>` | 20.02 | Yes / Yes | Yes / Yes |
| 2 | opt-in | cyc-nuc-003 | 197 | `gazebo-cross-host-2-opt-in-41` | SUBNET | `<LAN-IPv4-B>` | 20.05 | Yes / Yes | Yes / Yes |
| 3 | default | cyc-nuc-001 | 197 | `gazebo-cross-host-3-default-41` | LOCALHOST | `<loopback>` | 21.56 | No / No | No / No |
| 3 | default | cyc-nuc-003 | 197 | `gazebo-cross-host-3-default-41` | LOCALHOST | `<loopback>` | 21.41 | No / No | No / No |
| 3 | opt-in | cyc-nuc-001 | 197 | `gazebo-cross-host-3-opt-in-41` | SUBNET | `<LAN-IPv4-A>` | 20.01 | Yes / Yes | Yes / Yes |
| 3 | opt-in | cyc-nuc-003 | 197 | `gazebo-cross-host-3-opt-in-41` | SUBNET | `<LAN-IPv4-B>` | 20.02 | Yes / Yes | Yes / Yes |

[Sanitized forced-collision output](evidence/cross-host-isolation/loopback-two-host.txt)

The review rerun selected an alternate headless image through
`GZ_HEADLESS_IMAGE` and reproduced three consecutive passing pairs.

[Sanitized review rerun output](evidence/cross-host-isolation/loopback-review-rerun.txt)

The headless smoke passed on cyc-nuc-003. On cyc-nuc-001 the
WebSocket smoke exchanged messages and loaded the test mesh. Chromium
rendered five changing canvas samples from the viewer and captured 879
pendulum poses. The frozen headless and stream controls failed as expected.

[Sanitized smoke output](evidence/cross-host-isolation/loopback-smoke.txt)

Earlier tests with host-derived partitions and preliminary forced-collision
runs without a discovery relay recorded intermittent one-way Gazebo opt-in
misses. Both ROS directions continued to pass.
An earlier forced-partition check with `GZ_IP` unset saw peer Gazebo discovery
in both directions without delivering peer payloads.

[Earlier two-host output](evidence/cross-host-isolation/two-host-run.txt) ·
[Sequential startup output](evidence/cross-host-isolation/loopback-sequential-attempt.txt) ·
[Multicast-only output](evidence/cross-host-isolation/loopback-multicast-attempt.txt)

## Reproduce

Use two dedicated Linux Docker checkouts at the same physical path on the
same LAN. Run the following from a clean checkout on the controller. Set
`GZ_ISOLATION_SSH` to a BatchMode SSH wrapper if the short names need
site-specific routing. On the rootless NUCs the wrapper also prepends
`$HOME/gazebo_ws_jobs/gazebo-109/.job-bin` to the remote probe's `PATH`.
It also exports `CONFIG_GEN_IMAGE=gzws/gazebo-109:config-gen` on the remote
side. Setup uses this labeled helper for its stdin-only table check. The
probe runs that check as UID and GID 1000 because the lab login IDs fall
outside the rootless mapping. The simulator uses the Dockerfile's default
UID and group. Set `APT_MIRROR_UBUNTU` on each remote host to use the main
Ubuntu archive as in this run, or leave it unset for the Dockerfile default.
Grant that mapped UID access only to the scratch data mounts.

```bash
set -eo pipefail
export GZ_ISOLATION_SSH=${GZ_ISOLATION_SSH:-ssh}
for host in cyc-nuc-001 cyc-nuc-003; do
  "$GZ_ISOLATION_SSH" -o BatchMode=yes "$host" 'mkdir ~/gazebo_ws_jobs/gazebo-109'
  git ls-files -z | rsync -a --from0 --files-from=- -e "$GZ_ISOLATION_SSH -o BatchMode=yes" \
    ./ "$host:gazebo_ws_jobs/gazebo-109/"
  "$GZ_ISOLATION_SSH" -o BatchMode=yes "$host" 'bash -e -o pipefail' <<'REMOTE'
cd ~/gazebo_ws_jobs/gazebo-109
source script/ci/ros_io.sh
docker pull "$ROS_SIDECAR_IMAGE"
labels=(--label ws=gazebo_ws --label owner=gazebo-109)
docker build --target headless --build-arg TEST_TOOLS_IMAGE=scratch \
  --build-arg APT_MIRROR_UBUNTU --build-arg USER_NAME="$(id -un)" \
  "${labels[@]}" -t gzws/gazebo-109:headless .
docker build "${labels[@]}" -t gzws/gazebo-109:config-gen \
  -f .base/dockerfile/Dockerfile.config-gen .base/dockerfile/config-gen
mkdir -p .job-bin gz-sim/{fuel,gui,log,io} ros/log
install -m 755 .base/dockerfile/toml_bridge.py .job-bin/toml-bridge
tools=$(sed -n 's/^ARG TEST_TOOLS_IMAGE=//p' Dockerfile)
id=$(docker create "${labels[@]}" "$tools" true)
docker cp "$id:/usr/local/bin/config-gen" .job-bin/config-gen
docker rm "$id"
mapped=$(docker run --rm --ipc=none "${labels[@]}" "$ROS_SIDECAR_IMAGE" cat /proc/self/uid_map |
  awk '$1 <= 1000 && 1000 < $1 + $3 {print $2 + 1000 - $1}')
setfacl -m "u:${mapped:?}:rwx" gz-sim/{fuel,gui,log,io} ros/log
REMOTE
done
./script/ci/cross_host_isolation.sh cyc-nuc-001 cyc-nuc-003
```

The optional third argument defaults to `gazebo_ws_jobs/gazebo-109` relative
to the SSH login directory. The opt-in phase uses the source address of
each host's default IPv4 route. Set `GZ_CI_OWNER` and `GZ_HEADLESS_IMAGE`
on the controller to override `gazebo-109` and `gzws/gazebo-109:headless`.
The selected image must exist on both hosts.

The probe runs three default/opt-in pairs using the normal setup, run and
exec wrappers. In each phase both hosts use a forced shared ROS domain and
Gazebo partition, simulating a collision between identical checkouts on
cloned hosts. The default phase keeps the generated interfaces and discovery
range. The opt-in phase switches to LAN IPv4 addresses and `SUBNET`. It
sets reciprocal `GZ_RELAY` addresses and uses dedicated Gazebo discovery
ports 11317 (messages) and 11318 (services) on both hosts.
Each host publishes a distinct `Twist.linear.x` on `/cmd_vel`, and its
simulator publishes `/world/cross_host_0/stats` or
`/world/cross_host_1/stats`. The probe verifies local delivery, then observes
for at least 20 seconds. The opt-in phase allows up to 100 seconds per host
for discovery and retries Gazebo subscriptions in 10-second windows.
The probe removes its labeled containers, temporary image tags, and ROS
domain reservations. On each host, run
`~/gazebo_ws_jobs/tools/docker-sweep.sh --owner gazebo-109` and remove the
dedicated scratch checkout when finished.
