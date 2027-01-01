# Cross-host isolation

Gazebo Transport defaults to loopback (`GZ_IP=127.0.0.1`), and
ROS 2 discovery defaults to `LOCALHOST`. The checkout also supplies a
reserved ROS domain and a Gazebo partition derived from the checkout path
and machine ID. Starting a container fills in any missing settings in
`.env.local`.

In `LOCALHOST`, all launcher targets use Docker bridge networking so Fuel
downloads and development tools retain outbound access. No discovery or
Transport data ports are published. Only `stream` publishes its WebSocket
and viewer ports on host loopback. IPC is private except for `gui`, which
shares host IPC for X11. LAN interfaces and relays require `SUBNET`.
This assumes normal Docker bridge filtering and no direct LAN route into
the container network. It does not isolate other containers on the same bridge.
Attach clients with `docker exec` or
`--network container:<sim>`. A matching partition does not authenticate
a peer. In Transport 13.7.1 the [UDP discovery listener](https://github.com/gazebosim/gz-transport/blob/gz-transport13_13.7.1/include/gz/transport/Discovery.hh#L217-L225)
binds all interfaces. A [relay announcement](https://github.com/gazebosim/gz-transport/blob/gz-transport13_13.7.1/include/gz/transport/Discovery.hh#L1002-L1012)
can make a [subscriber connect out](https://github.com/gazebosim/gz-transport/blob/gz-transport13_13.7.1/src/NodeShared.cc#L1141-L1156)
even when its own TCP listeners use loopback.

`SUBNET` opts into host networking for the entire simulator. To share ROS 2 traffic across hosts, set the same `ROS_DOMAIN_ID` and
`ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET` on each participant. To share Gazebo
Transport traffic, set the same `GZ_PARTITION` and set `GZ_IP` to each
participant's own LAN IPv4 address. Set each participant's `GZ_RELAY` to
the other host's LAN IPv4 address. On both hosts, set
`GZ_DISCOVERY_MSG_PORT=11317` and `GZ_DISCOVERY_SRV_PORT=11318`. The relay
addresses intermittent LAN multicast discovery, and the dedicated UDP
ports separate the session's discovery from processes using the default
ports. Recreate the containers after editing `.env.local`.

## 2027-01-01 — Relay injection (#111)

Use dedicated test hosts. In each direction the second host runs a publisher
from the pinned rc2 layer for 15 seconds, with the simulator's partition
and `GZ_RELAY=<LAN-IPv4-A>` when A is the simulator. The publisher sends
150 marked messages per topic. Two Gazebo subscribers inside the headless
container count `Twist.linear.x = 111` and `Clock.sim.sec = 111111111`.
The rc2 sidecar runs the clock bridge and a ROS subscriber that counts
the same timestamp. Ordinary simulator time and local velocity messages
check that the listeners work. Any marked delivery fails the default
phase. The SUBNET phase requires all three counters to be positive.

The columns count marked Gazebo velocity, Gazebo clock and ROS clock
messages in that order. The baseline used the launcher and network
configuration from `fca3b83b` with the sidecar on the host network.
The fixed run used the bridge changes on `2eed1c01`. The simulator
is the receiver.

| Publisher → simulator | Mode | Baseline | With #111 |
| --- | --- | --- | --- |
| cyc-nuc-003 → cyc-nuc-001 | LOCALHOST | 149 / 149 / 149 | 0 / 0 / 0 |
| cyc-nuc-001 → cyc-nuc-003 | LOCALHOST | 149 / 149 / 149 | 0 / 0 / 0 |
| cyc-nuc-003 → cyc-nuc-001 | SUBNET | 149 / 149 / 149 | 149 / 149 / 149 |
| cyc-nuc-001 → cyc-nuc-003 | SUBNET | 149 / 149 / 149 | 149 / 149 / 149 |

The original probe also passed three consecutive default/SUBNET pairs
on the bridge configuration. All six default observations saw local traffic
and no peer discovery or payload. All six SUBNET observations saw local and
peer traffic on ROS and Gazebo. A fresh Fuel download succeeded in the
headless image on cyc-nuc-001 with bridge networking.

Both hosts held the lab performance lock for each run. The table shows
one-minute load before and after each run.

| Host | Baseline injection | Bridge injection and three passive pairs |
| --- | --- | --- |
| cyc-nuc-001 | 0.57 → 0.29 | 0.52 → 0.45 |
| cyc-nuc-003 | 0.71 → 0.64 | 0.57 → 0.59 |

## 2027-01-01 — Docker-only helper rerun (#109)

**Three consecutive pairs passed** on cyc-nuc-001 (A) and cyc-nuc-003 (B).
Both built headless from Gazebo `f3ad3714384c7618338f353d0492b687c22ac22f`
with the helper forwarding changes. Both pulled `gazebo_ros_io-sidecar:v0.1.0-rc2`
at `sha256:862ef93eab1828bdb4c2986dc7725366b1477e5924071ed429e9aa0ce0e1e0a4`.

The controller supplied both helper images over SSH. Both hosts used ROS
domain 197 and the same partition in each phase. All 12 probes received
both local payloads. Peer results apply to each direction.

| Pair | Phase | cyc-nuc-001 listen (s) | cyc-nuc-003 listen (s) | Peer ROS discovery / payload | Peer Gazebo discovery / payload |
| ---: | --- | ---: | ---: | --- | --- |
| 1 | default | 21.39 | 21.32 | No / No | No / No |
| 1 | opt-in | 20.01 | 20.02 | Yes / Yes | Yes / Yes |
| 2 | default | 21.37 | 21.32 | No / No | No / No |
| 2 | opt-in | 20.10 | 20.11 | Yes / Yes | Yes / Yes |
| 3 | default | 21.28 | 21.30 | No / No | No / No |
| 3 | opt-in | 20.06 | 20.08 | Yes / Yes | Yes / Yes |

[Controller output](evidence/cross-host-isolation/rc2-docker-helpers.txt)
includes all 12 configuration lines and observations from a single run.
Fast DDS reported missing shared memory with `--ipc=none` during the
default phases. All network checks passed, and both hosts reported zero
owned project containers after each pair.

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
ran all six phases without interruption. Concurrent output interleaved the
two pair 2 opt-in configuration lines. The evidence reconstructs those
lines from the settings checked by the probe. Both hosts’ observation
lines were captured directly. Fast DDS reported missing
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
site-specific routing. The wrapper only needs to route SSH. The controller
forwards both helper image references to each host. The probe runs the
stdin-only config-gen table check as UID and GID 1000 because the login
IDs fall outside the rootless mapping. The simulator uses the Dockerfile's
default UID and group. The example grants the mapped UID access only to
the scratch data mounts. Use a dedicated owner label and unused image tags.

```bash
set -eo pipefail
export GZ_ISOLATION_SSH=${GZ_ISOLATION_SSH:-ssh}
export GZ_CI_OWNER=gazebo-109
export GZ_HEADLESS_IMAGE="gzws/$GZ_CI_OWNER:headless"
export CONFIG_GEN_IMAGE="gzws/$GZ_CI_OWNER:config-gen"
export TOML_BRIDGE_IMAGE="gzws/$GZ_CI_OWNER:toml-bridge"
for host in cyc-nuc-001 cyc-nuc-003; do
  "$GZ_ISOLATION_SSH" -o BatchMode=yes "$host" 'mkdir -p ~/gazebo_ws_jobs && mkdir ~/gazebo_ws_jobs/gazebo-109'
  git ls-files -z | rsync -a --from0 --files-from=- -e "$GZ_ISOLATION_SSH -o BatchMode=yes" \
    ./ "$host:gazebo_ws_jobs/gazebo-109/"
  "$GZ_ISOLATION_SSH" -o BatchMode=yes "$host" "bash -e -o pipefail -s -- '$GZ_HEADLESS_IMAGE' '$CONFIG_GEN_IMAGE' '$TOML_BRIDGE_IMAGE'" <<'REMOTE'
cd ~/gazebo_ws_jobs/gazebo-109
source script/ci/ros_io.sh
docker pull "$ROS_SIDECAR_IMAGE"
labels=(--label ws=gazebo_ws --label owner=gazebo-109)
docker build --target headless --build-arg TEST_TOOLS_IMAGE=scratch \
  --build-arg APT_MIRROR_UBUNTU=archive.ubuntu.com --build-arg USER_NAME="$(id -un)" \
  "${labels[@]}" -t "$1" .
docker build "${labels[@]}" -t "$2" \
  -f .base/dockerfile/Dockerfile.config-gen .base/dockerfile/config-gen
docker build "${labels[@]}" -t "$3" \
  -f .base/dockerfile/Dockerfile.toml-bridge .base/dockerfile
mkdir -p gz-sim/{fuel,gui,log,io} ros/log
mapped=$(docker run --rm --ipc=none "${labels[@]}" "$ROS_SIDECAR_IMAGE" cat /proc/self/uid_map |
  awk '$1 <= 1000 && 1000 < $1 + $3 {print $2 + 1000 - $1}')
setfacl -m "u:${mapped:?}:rwx" gz-sim/{fuel,gui,log,io} ros/log
REMOTE
done
GZ_INJECTION=1 ./script/ci/cross_host_isolation.sh cyc-nuc-001 cyc-nuc-003 gazebo_ws_jobs/gazebo-109
./script/ci/cross_host_isolation.sh cyc-nuc-001 cyc-nuc-003 gazebo_ws_jobs/gazebo-109
```

The optional third argument defaults to `gazebo_ws_jobs/gazebo-cross-host` relative
to the SSH login directory. The opt-in phase uses the source address of
each host's default IPv4 route. Set `GZ_CI_OWNER` and `GZ_HEADLESS_IMAGE`
on the controller to override `gazebo-cross-host` and `gzws/gazebo-cross-host:headless`.
The selected image must exist on both hosts.

Without `GZ_INJECTION=1` the probe runs three default/opt-in pairs using the normal setup, run and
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
domain reservations. After checking the output, run this on each host
from outside the dedicated checkout. The pinned upstream images stay cached.

```bash
docker ps -aq --filter label=owner=gazebo-109 | xargs -r docker rm -f
docker images -q --filter label=owner=gazebo-109 | sort -u | xargs -r docker rmi
rm -rf -- ~/gazebo_ws_jobs/gazebo-109
```
