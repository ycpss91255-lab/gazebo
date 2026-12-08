# Cross-host isolation

Gazebo Transport defaults to loopback (`GZ_IP=127.0.0.1`), and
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

## Results

Three consecutive default/opt-in pairs passed. The default phase kept ROS
and Gazebo discovery and payloads local in both directions, even with the
same ROS domain and Gazebo partition. The opt-in used reciprocal Gazebo
discovery relays. Both hosts observed peer ROS and Gazebo discovery and
received peer payloads. Every probe received its own ROS and Gazebo payloads.
The partition suffix `-41` is the shell process ID of the probe controller.

| Run | Phase | Observer | ROS domain | Gazebo partition | ROS discovery | GZ_IP | Listen (s) | Peer ROS discovery / payload | Peer Gazebo discovery / payload |
| --- | --- | --- | ---: | --- | --- | --- | ---: | --- | --- |
| 1 | default | core.cyc-nuc-001 | 197 | `gazebo-cross-host-1-default-41` | LOCALHOST | `127.0.0.1` | 22.25 | No / No | No / No |
| 1 | default | core.cyc-nuc-003 | 197 | `gazebo-cross-host-1-default-41` | LOCALHOST | `127.0.0.1` | 21.59 | No / No | No / No |
| 1 | opt-in | core.cyc-nuc-001 | 197 | `gazebo-cross-host-1-opt-in-41` | SUBNET | `<LAN-IPv4-A>` | 20.07 | Yes / Yes | Yes / Yes |
| 1 | opt-in | core.cyc-nuc-003 | 197 | `gazebo-cross-host-1-opt-in-41` | SUBNET | `<LAN-IPv4-B>` | 20.09 | Yes / Yes | Yes / Yes |
| 2 | default | core.cyc-nuc-001 | 197 | `gazebo-cross-host-2-default-41` | LOCALHOST | `127.0.0.1` | 21.51 | No / No | No / No |
| 2 | default | core.cyc-nuc-003 | 197 | `gazebo-cross-host-2-default-41` | LOCALHOST | `127.0.0.1` | 21.37 | No / No | No / No |
| 2 | opt-in | core.cyc-nuc-001 | 197 | `gazebo-cross-host-2-opt-in-41` | SUBNET | `<LAN-IPv4-A>` | 20.02 | Yes / Yes | Yes / Yes |
| 2 | opt-in | core.cyc-nuc-003 | 197 | `gazebo-cross-host-2-opt-in-41` | SUBNET | `<LAN-IPv4-B>` | 20.05 | Yes / Yes | Yes / Yes |
| 3 | default | core.cyc-nuc-001 | 197 | `gazebo-cross-host-3-default-41` | LOCALHOST | `127.0.0.1` | 21.56 | No / No | No / No |
| 3 | default | core.cyc-nuc-003 | 197 | `gazebo-cross-host-3-default-41` | LOCALHOST | `127.0.0.1` | 21.41 | No / No | No / No |
| 3 | opt-in | core.cyc-nuc-001 | 197 | `gazebo-cross-host-3-opt-in-41` | SUBNET | `<LAN-IPv4-A>` | 20.01 | Yes / Yes | Yes / Yes |
| 3 | opt-in | core.cyc-nuc-003 | 197 | `gazebo-cross-host-3-opt-in-41` | SUBNET | `<LAN-IPv4-B>` | 20.02 | Yes / Yes | Yes / Yes |

[Sanitized forced-collision output](evidence/cross-host-isolation/loopback-two-host.txt)

The review rerun selected an alternate headless image through
`GZ_HEADLESS_IMAGE` and reproduced three consecutive passing pairs.

[Sanitized review rerun output](evidence/cross-host-isolation/loopback-review-rerun.txt)

The headless smoke passed on core.cyc-nuc-003. On core.cyc-nuc-001 the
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

Use dedicated scratch checkouts at the same physical path on two Linux Docker
hosts on the same LAN. Build the labeled headless image on each host.

```bash
set -e
for host in core.cyc-nuc-001 core.cyc-nuc-003; do
  ssh "$host" 'mkdir ~/work-60'
  git ls-files -z | rsync -a --from0 --files-from=- ./ "$host:work-60/gazebo/"
  ssh "$host" 'cd ~/work-60/gazebo && docker build --target headless \
    --build-arg TEST_TOOLS_IMAGE=scratch --build-arg APT_MIRROR_UBUNTU=archive.ubuntu.com \
    --build-arg USER_NAME="$(id -un)" --build-arg USER_UID="$(id -u)" \
    --build-arg USER_GROUP="$(id -gn)" --build-arg USER_GID="$(id -g)" \
    --label owner=gazebo-60 -t gazebo:issue-60-headless .'
done
./script/ci/cross_host_isolation.sh core.cyc-nuc-001 core.cyc-nuc-003 work-60/gazebo
```

The third argument defaults to `work-60/gazebo` relative to the SSH login
directory. Set `GZ_ISOLATION_SSH` to an SSH wrapper for site-specific routing
and use the same route for the setup commands. The opt-in phase uses the
source address of each host's default IPv4 route. Set `GZ_CI_OWNER` and
`GZ_HEADLESS_IMAGE` on the controller to override the defaults `gazebo-60`
and `gazebo:issue-60-headless`. The selected image must exist on both hosts.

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
domain reservations. Remove the scratch checkout and any headless image
you built for the probe from both hosts when done.
