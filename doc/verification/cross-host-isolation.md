# Cross-host isolation

The probe runs on two Linux Docker hosts on the same LAN, with fresh copies
of the repository at the same physical path. It checks peer discovery and
message delivery for both ROS 2 and Gazebo Transport in both directions.
The default phase uses the checkout's generated network settings. The opt-in
phase uses a shared ROS domain with `SUBNET`, a shared Gazebo partition, and
each host's LAN IPv4 address as `GZ_IP`. The positive control assumes the
default IPv4 route selects that LAN address.

## Results

Both NUCs used the same resolved checkout path and shared a LAN subnet.
Both derived ROS domain `101`. ROS discovery stayed local and Gazebo
derived distinct partitions by hashing each host's machine ID with the
checkout path. The control restored peer discovery and payload delivery
in both directions. Both probes received their own payloads in every run.

A separate verifier run forced a shared Gazebo partition with `GZ_IP`
unset. Both hosts discovered the peer Gazebo publisher, but neither
received its payload. Use unique machine IDs when provisioning hosts from
the same image. CI checks that different machine IDs yield distinct
partitions at an identical checkout path.

| Observer | Mode | ROS domain | Gazebo partition | ROS discovery | GZ_IP | Listen (s) | Peer ROS discovery / payload | Peer Gazebo discovery / payload |
| --- | --- | --- | --- | --- | --- | ---: | --- | --- |
| core.cyc-nuc-001 | default | 101 | `gazebo-c53c305c14b01c19ea709e3b` | LOCALHOST | `<unset>` | 21.75 | No / No | No / No |
| core.cyc-nuc-003 | default | 101 | `gazebo-e5ec617520fff2b78ad47fa4` | LOCALHOST | `<unset>` | 21.97 | No / No | No / No |
| core.cyc-nuc-001 | opt-in | 197 | `gazebo-cross-host-control` | SUBNET | `<LAN-IPv4-A>` | 21.55 | Yes / Yes | Yes / Yes |
| core.cyc-nuc-003 | opt-in | 197 | `gazebo-cross-host-control` | SUBNET | `<LAN-IPv4-B>` | 20.10 | Yes / Yes | Yes / Yes |

A round 2 rerun reproduced default isolation in both directions. In that
run, the opt-in restored peer ROS traffic on both hosts and peer Gazebo
traffic on core.cyc-nuc-001. core.cyc-nuc-003 saw no peer Gazebo publisher
or payload during its observation window. The probe exited with an error.
A second run passed both phases in both directions with the same settings.

The LAN addresses are redacted as `<LAN-IPv4-A>` and `<LAN-IPv4-B>`.
[Sanitized probe output](evidence/cross-host-isolation/two-host-run.txt)

## Reproduce

Use dedicated scratch checkouts. These commands use the normal setup, run
and exec wrappers, and a Compose override that adds the probe's ownership
label. They assume the two hosts expose Docker Compose over SSH.

```bash
for host in core.cyc-nuc-001 core.cyc-nuc-003; do
  ssh "$host" 'mkdir ~/work-60' || break
  git ls-files -z | rsync -a --from0 --files-from=- ./ "$host:work-60/gazebo/" || break
  ssh "$host" 'cd ~/work-60/gazebo && docker build --target headless \
    --build-arg TEST_TOOLS_IMAGE=scratch --build-arg APT_MIRROR_UBUNTU=archive.ubuntu.com \
    --build-arg USER_NAME="$(id -un)" --build-arg USER_UID="$(id -u)" \
    --build-arg USER_GROUP="$(id -gn)" --build-arg USER_GID="$(id -g)" \
    --label owner=gazebo-60 -t gazebo:issue-60-headless .' || break
done
bash script/ci/cross_host_isolation.sh core.cyc-nuc-001 core.cyc-nuc-003
```

`GZ_ISOLATION_SSH` can point to an SSH wrapper for site-specific routing.
The probe removes its labeled containers, temporary image tags, and ROS
domain reservations when it exits. Remove the scratch directories and the
`gazebo:issue-60-headless` image on both hosts when done.

On each host, `/cmd_vel` carries a host-specific `Twist.linear.x` value.
The simulator publishes `/world/cross_host_0/stats` on the first host and
`/world/cross_host_1/stats` on the second. Each probe listens for at least
20 seconds after receiving its own ROS and Gazebo messages. A peer publisher
or payload fails the default phase. The control requires both discovery and
delivery from the peer.
