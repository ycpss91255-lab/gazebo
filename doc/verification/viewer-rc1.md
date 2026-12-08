# Gazebo browser viewer RC1 verification

Tested on 2026-12-08 against Gazebo main at `4f5bb783c0c41cfa233bec6954283f23aea5fc7d` with Docker Engine 29.10.1 and Playwright 1.55.1. The stream stage hosted the world and WebSocket server. The browser sidecar used the published `ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1` image at digest `sha256:2cf4e5fe5f7d7f7a2d8fce52b332d52604a0c36c074d564f06330b9536347725`.

| Step | Command | RC | Result |
| --- | --- | ---: | --- |
| 1. Fresh main | `git clone --branch main … clean` and `git switch -c docs/viewer-rc1-test` | 0, 0 | Pass. Fresh checkout at the commit above. |
| 1. Clear viewer images | `docker image ls`, filtered by Gazebo viewer repository, and one `docker image rm` per tag | 0 | Pass. Removed 20 tags. The filtered list was empty afterward. |
| 1. Clear published RC1 | `docker image rm ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1` | 1 | Already absent. Docker reported no such image before the stream hook ran. |
| 2. First README attempt | `just docker build -t stream` and `just docker run -t stream -d` | 1, 1 | Failed before the viewer hook. Buildx could not write its activity file under the read-only Docker client directory. |
| 2. First writable-client retry | `just docker build -t stream` and `just docker run -t stream -d` on Docker’s default daemon | 0, 143 (session) | Incomplete. The sim container started and the command session ended before a pull was observed. The container was removed. |
| 2. Build and boot after moving client state | `just docker build -t stream` and `just docker run -t stream -d` | 0, 0 | Pass. The hook reported the GHCR pull and both containers came up. |
| 2. Launch pendulum | `just docker exec -t stream gz-up stream` | 137 at stop | Pass. The foreground workload served the world throughout the browser capture, then exited when the container stopped. |
| 2. Chromium scene and motion | `bash capture.sh pendulum` | 0 | Pass. Two screenshots 4,152 ms apart changed. The tracked arm moved 0.7696 m across 1,334 streamed poses. |
| 2. Encode and verify MP4 | `ffmpeg`, `ffprobe`, and decoded frame hashes | 0 | Pass. H.264, 640×480, 9.96 s, 43,421 bytes, 239 distinct frames. |
| 2. Stop pendulum stack | `just docker stop` and filtered `docker ps -a` | 0, 0 | Pass. Both containers gone. |
| 2. Run camera_bot | `just docker run -t stream -d` and `GZ_SCENE_STAGE=stream just run scene example/camera_bot.yaml` | 0, 137 at stop | Pass. The scene stayed active through the screenshot. The foreground workload exited when the container stopped. |
| 2. Capture camera_bot | `bash capture.sh camera_bot` | 0 | Pass. Chromium reached scene-ready and decoded the camera_bot entity in the scene. |
| 2. Stop camera_bot stack | `just docker stop` and filtered `docker ps -a` | 0, 0 | Pass. Both containers gone. |
| 3. Transcript | Command excerpts below | — | Included with actual return codes. |
| 4. PR evidence | `gh pr create --attach` | — | Screenshots in the checkout and inline media on the PR. |
| 5. Hosted CI | `gh pr checks --watch` | — | See PR checks for the hosted result. |

The stream checkout used WebSocket port 43477, viewer HTTP port 48625, partition `gazebo-rc1-25c8ceb606c5da7d`, and ROS domain 63. The successful retry used writable `DOCKER_CONFIG` with the original rootless daemon. The viewer selection used `GZ_VIEWER_IMAGE` throughout. The stream image was built from this checkout and the viewer came from GHCR.

The scratch browser runner used the repository's `test/e2e/record_scene.mjs` and existing probe dependencies with screenshot capture added. It ran headless Chromium with SwiftShader, checked scene-ready, compared rendered canvas pixels, and checked Gazebo pose frames. It checked the camera_bot entity from the scene response. The workload exit codes were collected after `just docker stop`.

## Screenshots

- [Pendulum, first frame](evidence/rc1/pendulum-01.png) (7,581 bytes)
- [Pendulum, 4.152 s later](evidence/rc1/pendulum-02.png) (7,420 bytes)
- [camera_bot and the two markers](evidence/rc1/camera-bot.png) (17,584 bytes)

## Transcript

Docker build progress, wrapper configuration dumps, and repetitive Gazebo messages are abbreviated. `viewer_images` filters `docker image ls --format '{{.Repository}}:{{.Tag}} {{.ID}}'` for Gazebo viewer repository names. `list_project` lists all containers matching this checkout's project name, and `assert_stopped` checks that the result is empty.

```text
$ git clone --branch main https://github.com/ycpss91255-lab/gazebo.git clean
Cloning into 'clean'...
[exit 0]

$ git -C clean switch -c docs/viewer-rc1-test
Switched to a new branch 'docs/viewer-rc1-test'
[exit 0]
```

### Fresh clone and first attempt

```text
$ git rev-parse HEAD
4f5bb783c0c41cfa233bec6954283f23aea5fc7d
[exit 0]

$ viewer_images
gazebo-web-viewer-r4:devel-test 10c8b11844fa
parity-codex-679669/gazebo_web_viewer:e2e-test 9ed491bcf99d
parity-codex-679669/gazebo_web_viewer:devel-test 7607bb916c81
cyc/gazebo_web_viewer:runtime ae2f85070106
parity-codex-679669/gazebo_web_viewer:runtime-test 4d6bc5054bb9
parity-codex-679669/gazebo_web_viewer:example 89f6d58f91c8
parity-codex-679669/gazebo_web_viewer:runtime 3b65528cbe9d
gazebo-web-viewer:parity-r2 451608006a82
gazebo-web-viewer:parity-r1 e7333cb71940
gazebo-web-viewer:round2 d35ae861e734
gazebo-web-viewer:gazebo-demo 6ccf57a42d72
gazebo-web-viewer:r3-verify 3852e171be6f
gazebo-web-viewer:gazebo-demo-10-26329 3f7504c2932e
gazebo-web-viewer:gazebo-demo-14-6950 9920dcfbe619
gazebo-web-viewer:viewer-r3-buont5 bff6e53eeeab
gazebo-web-viewer:local 4ad017610100
gazebo-web-viewer:harmonic-test 8cfc6a4ebeb0
gazebo-web-viewer:producer-r3-buont5 22373e649128
gazebo-web-viewer:verify-runtime-test 1f5db7e4b3a2
gazebo-web-viewer:e2e c773509bb4ef
[exit 0]

$ docker image rm gazebo-web-viewer-r4:devel-test
Untagged: gazebo-web-viewer-r4:devel-test
Deleted: sha256:10c8b11844fa59f7df81b3cb0da88245d8983b6882df58f766835e3e31e38024
[exit 0]

$ docker image rm parity-codex-679669/gazebo_web_viewer:e2e-test
Untagged: parity-codex-679669/gazebo_web_viewer:e2e-test
Deleted: sha256:9ed491bcf99d75b951a7c4971c16513b22d3ed991f8c3e0a96def9678e19d578
[exit 0]

$ docker image rm parity-codex-679669/gazebo_web_viewer:devel-test
Untagged: parity-codex-679669/gazebo_web_viewer:devel-test
Deleted: sha256:7607bb916c81a5f533efdf26d26e133e29373071c80d731e4e166df4f1362be0
[exit 0]

$ docker image rm cyc/gazebo_web_viewer:runtime
Untagged: cyc/gazebo_web_viewer:runtime
Deleted: sha256:ae2f850701065b47e0643a49b405469dcb8e24001d12a0265b3a68d3c37b9aba
[exit 0]

$ docker image rm parity-codex-679669/gazebo_web_viewer:runtime-test
Untagged: parity-codex-679669/gazebo_web_viewer:runtime-test
Deleted: sha256:4d6bc5054bb9b5b530835535c21e7981ff68fe2a04032c698061351aee555ae0
[exit 0]

$ docker image rm parity-codex-679669/gazebo_web_viewer:example
Untagged: parity-codex-679669/gazebo_web_viewer:example
Deleted: sha256:89f6d58f91c8d076b7e7dd7bf83c2416adca50191e69bc924a156b7aedcdb53a
[exit 0]

$ docker image rm parity-codex-679669/gazebo_web_viewer:runtime
Untagged: parity-codex-679669/gazebo_web_viewer:runtime
Deleted: sha256:3b65528cbe9d7fd72971e362699b451a908fcbef682049deaaf2fef7369f8fd9
[exit 0]

$ docker image rm gazebo-web-viewer:parity-r2
Untagged: gazebo-web-viewer:parity-r2
Deleted: sha256:451608006a82be1bdbba7d098957aec6c6114bae36e212bf4271d4ba36ff1421
[exit 0]

$ docker image rm gazebo-web-viewer:parity-r1
Untagged: gazebo-web-viewer:parity-r1
Deleted: sha256:e7333cb7194008bbc25fb833b59894ddaae9e0726563b9a5a79ce1132222ee87
[exit 0]

$ docker image rm gazebo-web-viewer:gazebo-demo-10-26329
Untagged: gazebo-web-viewer:gazebo-demo-10-26329
Deleted: sha256:3f7504c2932e7afc723b32fb27127628c784c5c5ee0dd285bc60a1abd0df3ce9
[exit 0]

$ docker image rm gazebo-web-viewer:viewer-r3-buont5
Untagged: gazebo-web-viewer:viewer-r3-buont5
Deleted: sha256:bff6e53eeeab51689fa5b5f76ed89a4d6abf0364844244dee0f852d1334ac846
[exit 0]

$ docker image rm gazebo-web-viewer:gazebo-demo
Untagged: gazebo-web-viewer:gazebo-demo
Deleted: sha256:6ccf57a42d7253258a3b71fdcb719a49129c16474f4f5a6894ce7d633a409c1a
[exit 0]

$ docker image rm gazebo-web-viewer:gazebo-demo-14-6950
Untagged: gazebo-web-viewer:gazebo-demo-14-6950
Deleted: sha256:9920dcfbe6194382807776cf52961ba01878792fb18019c844a6c4e16737c751
[exit 0]

$ docker image rm gazebo-web-viewer:round2
Untagged: gazebo-web-viewer:round2
Deleted: sha256:d35ae861e734324747f9745ef5772913ec33568f8456d98e94bbff18a994a090
[exit 0]

$ docker image rm gazebo-web-viewer:r3-verify
Untagged: gazebo-web-viewer:r3-verify
Deleted: sha256:3852e171be6f7de03ebca35c5fa4b34903ed1a1edc339e78ade2e18327e135be
[exit 0]

$ docker image rm gazebo-web-viewer:local
Untagged: gazebo-web-viewer:local
Deleted: sha256:4ad017610100de8a150ed53860dbd009cb6e3f793f765a5fa011231272027579
[exit 0]

$ docker image rm gazebo-web-viewer:producer-r3-buont5
Untagged: gazebo-web-viewer:producer-r3-buont5
Deleted: sha256:22373e6491288457d768a0eeba373e346e2e5e7eab791e1ba33565906cfa3bc3
[exit 0]

$ docker image rm gazebo-web-viewer:harmonic-test
Untagged: gazebo-web-viewer:harmonic-test
Deleted: sha256:8cfc6a4ebeb06a52f34f765a22ab015c9b4bbb849511d8e263ee066e226f2315
[exit 0]

$ docker image rm gazebo-web-viewer:verify-runtime-test
Untagged: gazebo-web-viewer:verify-runtime-test
Deleted: sha256:1f5db7e4b3a205bb6bca4bf23df8d172ad51d3fd9d7d18459d5773b370272173
[exit 0]

$ docker image rm gazebo-web-viewer:e2e
Untagged: gazebo-web-viewer:e2e
Deleted: sha256:c773509bb4ef5501d4c5b91d701f7b39e1931e01d8e65bdfd4d25a099014ddba
[exit 0]

$ viewer_images
[exit 0]

$ ./script/checkout_identity.sh isolate
[checkout_identity] this checkout now builds and runs as "gazebo-clean-64a2fa03"
[checkout_identity] (written to /tmp/claude-1000/s/679669791909/scratchpad/codex/rc1-gazebo/clean/setup.local.toml)
[exit 0]

$ python3 -c $'import pathlib, secrets, socket\nsockets = [socket.socket(),socket.socket()]\nfor sock in sockets: sock.bind(("127.0.0.1",0))\nws,serve = [s.getsockname()[1] for s in sockets]\npartition = "gazebo-rc1-" + secrets.token_hex(8)\ndomain = 1 + secrets.randbelow(100)\nhost = f"network:\\n  public_ip: 127.0.0.1\\nstream:\\n  ports:\\n    ws: {ws}\\n    serve: {serve}\\n"\nenv = f"GZ_PARTITION={partition}\\nROS_DOMAIN_ID={domain}\\nGZ_WORLD=/opt/gazebo/example/worlds/pendulum.sdf\\n"\npathlib.Path("config/host.yaml").write_text(host)\npathlib.Path(".env.local").write_text(env)\nprint(host + env, end="")'
network:
  public_ip: 127.0.0.1
stream:
  ports:
    ws: 43477
    serve: 48625
GZ_PARTITION=gazebo-rc1-25c8ceb606c5da7d
ROS_DOMAIN_ID=63
GZ_WORLD=/opt/gazebo/example/worlds/pendulum.sdf
[exit 0]

$ just docker build -t stream
./script/build.sh "$@"
{"timestamp":"2026-12-08T11:14:30.994687Z","severity_text":"INFO","severity_number":9,"body":"build_bootstrap","attributes":{"service.name":"build","service.lang":"bash","code.filepath":"/tmp/claude-1000/s/679669791909/scratchpad/codex/rc1-gazebo/clean/.base/dist/script/docker/wrapper/../lib/wrapper.sh","code.lineno":640,"thread.id":"365","display":"First run — bootstrapping..."}}
ERROR: failed to build: failed to update builder last activity time: open /home/cyc/.docker/buildx/activity/.tmp-rootless2619723092: read-only file system
error: recipe `build` failed on line 84 with exit code 1
[exit 1]

$ docker image inspect ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1 --format \{\{.Id\}\}

Error response from daemon: No such image: ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1
[exit 1]

$ just docker run -t stream -d
./script/run.sh "$@"
 Image cyc/gazebo-clean-64a2fa03:stream pull access denied for cyc/gazebo-clean-64a2fa03, repository does not exist or may require 'docker login'
failed to update builder last activity time: open /home/cyc/.docker/buildx/activity/.tmp-default4150230305: read-only file system
error: recipe `run` failed on line 93 with exit code 1
[exit 1]

$ docker ps --filter name=gazebo-clean- --format \{\{.Names\}\}\ \{\{.Image\}\}\ \{\{.Status\}\}
[exit 0]
```

### Retry with writable Docker client state on the original rootless daemon

```text
$ docker image rm ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1
Error response from daemon: No such image: ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1
[exit 1]

$ just docker build -t stream
./script/build.sh "$@"
 Image cyc/gazebo-clean-64a2fa03:stream Building

























 Image cyc/gazebo-clean-64a2fa03:stream Built
[exit 0]

$ just docker run -t stream -d
./script/run.sh "$@"
 Container gazebo-clean-64a2fa03-stream-1 Creating
 Container gazebo-clean-64a2fa03-stream-1 Created
 Container gazebo-clean-64a2fa03-stream-1 Starting
 Container gazebo-clean-64a2fa03-stream-1 Started
0.1.0-rc1: Pulling from ycpss91255-lab/gazebo_web_viewer
Digest: sha256:2cf4e5fe5f7d7f7a2d8fce52b332d52604a0c36c074d564f06330b9536347725
Status: Downloaded newer image for ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1
ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1
c0a21ab873cf33c38d0c1fb3c55c95027442ea1082f69329d8b6aa31cd14a658
[exit 0]

$ docker ps -a --filter name=gazebo-clean-64a2fa03 --format \{\{.Names\}\}\ \{\{.Image\}\}\ \{\{.Status\}\}
cyc-gazebo-clean-64a2fa03-viewer-gazebo-clean-64a2fa03 ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1 Up Less than a second
gazebo-clean-64a2fa03-stream-1 cyc/gazebo-clean-64a2fa03:stream Up 6 seconds
[exit 0]

$ docker image inspect ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1 --format \{\{json\ .RepoDigests\}\}
["ghcr.io/ycpss91255-lab/gazebo_web_viewer@sha256:2cf4e5fe5f7d7f7a2d8fce52b332d52604a0c36c074d564f06330b9536347725"]
[exit 0]
```

### Pendulum launch

```text
$ just docker exec -t stream gz-up stream
./script/exec.sh "$@"
[Msg] Gazebo Sim Server v8.11.0
[Msg] Loading SDF world file[/opt/gazebo/example/worlds/pendulum.sdf].
error: recipe `exec` failed on line 137 with exit code 137
[exit 137]
```

### Browser captures and stack teardown

```text
$ bash capture.sh pendulum

added 17 packages in 1s
Pendulum screenshots 4152 ms apart; canvas pixels differ
scene-ready; canvas variance 127.41; 5 changed canvas samples; pendulum moved 0.7696 m across 1334 captured poses
[exit 0]

$ just docker stop
./script/stop.sh "$@"
 Container gazebo-clean-64a2fa03-stream-1 Stopping
 Container gazebo-clean-64a2fa03-stream-1 Stopped
 Container gazebo-clean-64a2fa03-stream-1 Removing
 Container gazebo-clean-64a2fa03-stream-1 Removed
{"timestamp":"2026-12-08T11:16:58.960882Z","severity_text":"INFO","severity_number":9,"body":"reclaim_scan","attributes":{"service.name":"reclaim","service.lang":"bash","code.filepath":"/tmp/claude-1000/s/679669791909/scratchpad/codex/rc1-gazebo/clean/.base/dist/script/docker/lib/project_reclaim.sh","code.lineno":791,"thread.id":"208","display":"scoped reclaim: 15 labelled network(s); keeping 15 whose checkout still exists, 0 with a container attached, 0 inside the 6h grace window; left alone 0 that record no readable checkout path and 0 whose age could not be read.","scanned":"15","live":"15","attached":"0","young":"0","unattributable":"0","age_unreadable":"0"}}
{"timestamp":"2026-12-08T11:16:59.571215Z","severity_text":"INFO","severity_number":9,"body":"reclaim_image_scan","attributes":{"service.name":"reclaim","service.lang":"bash","code.filepath":"/tmp/claude-1000/s/679669791909/scratchpad/codex/rc1-gazebo/clean/.base/dist/script/docker/lib/project_reclaim.sh","code.lineno":959,"thread.id":"208","display":"scoped reclaim: 0 labelled build image(s); keeping 0 whose checkout still exists and 0 inside the grace window; left alone 0 that record no readable checkout path.","scanned":"0","live":"0","young":"0","unattributable":"0"}}
[exit 0]

$ assert_stopped

[exit 0]

$ just docker run -t stream -d
./script/run.sh "$@"
 Container gazebo-clean-64a2fa03-stream-1 Creating
 Container gazebo-clean-64a2fa03-stream-1 Created
 Container gazebo-clean-64a2fa03-stream-1 Starting
 Container gazebo-clean-64a2fa03-stream-1 Started
63c5a2c30d861842a92b4059d570641e18c276a26f05ac27f2eb9a04dd9d9760
[exit 0]

$ list_project
cyc-gazebo-clean-64a2fa03-viewer-gazebo-clean-64a2fa03 ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1 Up Less than a second
gazebo-clean-64a2fa03-stream-1 cyc/gazebo-clean-64a2fa03:stream Up 1 second
[exit 0]

$ bash capture.sh camera_bot

added 17 packages in 1s
camera_demo scene-ready; camera_bot entity 8; canvas variance 308.04
[exit 0]

$ just docker stop
./script/stop.sh "$@"
 Container gazebo-clean-64a2fa03-stream-1 Stopping
 Container gazebo-clean-64a2fa03-stream-1 Stopped
 Container gazebo-clean-64a2fa03-stream-1 Removing
 Container gazebo-clean-64a2fa03-stream-1 Removed
{"timestamp":"2026-12-08T11:17:22.836692Z","severity_text":"INFO","severity_number":9,"body":"reclaim_scan","attributes":{"service.name":"reclaim","service.lang":"bash","code.filepath":"/tmp/claude-1000/s/679669791909/scratchpad/codex/rc1-gazebo/clean/.base/dist/script/docker/lib/project_reclaim.sh","code.lineno":791,"thread.id":"1787","display":"scoped reclaim: 15 labelled network(s); keeping 15 whose checkout still exists, 0 with a container attached, 0 inside the 6h grace window; left alone 0 that record no readable checkout path and 0 whose age could not be read.","scanned":"15","live":"15","attached":"0","young":"0","unattributable":"0","age_unreadable":"0"}}
{"timestamp":"2026-12-08T11:17:23.435789Z","severity_text":"INFO","severity_number":9,"body":"reclaim_image_scan","attributes":{"service.name":"reclaim","service.lang":"bash","code.filepath":"/tmp/claude-1000/s/679669791909/scratchpad/codex/rc1-gazebo/clean/.base/dist/script/docker/lib/project_reclaim.sh","code.lineno":959,"thread.id":"1787","display":"scoped reclaim: 0 labelled build image(s); keeping 0 whose checkout still exists and 0 inside the grace window; left alone 0 that record no readable checkout path.","scanned":"0","live":"0","young":"0","unattributable":"0"}}
[exit 0]

$ assert_stopped

[exit 0]
```

### camera_bot launch

```text
$ just run scene example/camera_bot.yaml
[Msg] Gazebo Sim Server v8.11.0
[Msg] Loading SDF world file[/tmp/gz-scene-w_7mzfmz/scene.sdf].
[Msg] Serving world controls on [/world/camera_demo/control], [/world/camera_demo/control/state] and [/world/camera_demo/playback/control]
[Msg] Serving GUI information on [/world/camera_demo/gui/info]
error: recipe `scene` failed on line 6 with exit code 137
[exit 137]
```

### Video encoding and verification

```text
$ media ffmpeg -hide_banner -loglevel error -sseof -10 -i demo.webm -an -vf scale=640:-2\,fps=24 -c:v libx264 -crf 24 -pix_fmt yuv420p -movflags +faststart demo.mp4
[exit 0]

$ media ffprobe -v error -show_entries format=duration\,size:stream=codec_name\,width\,height -of json demo.mp4
{
    "programs": [

    ],
    "stream_groups": [

    ],
    "streams": [
        {
            "codec_name": "h264",
            "width": 640,
            "height": 480
        }
    ],
    "format": {
        "duration": "9.958333",
        "size": "43421"
    }
}
[exit 0]

$ bash -o pipefail -c docker\ run\ --rm\ --label\ owner=codex-rc1-gazebo\ --name\ \"gazebo-rc1-framemd5-\$\$\"\ -v\ \"\$PWD/media:/media:ro\"\ --entrypoint\ ffmpeg\ jrottenberg/ffmpeg:7.1-ubuntu\ -v\ error\ -i\ /media/demo.mp4\ -f\ framemd5\ -\ \|\ awk\ \"\!/\^#/\ \{print\ \\\$NF\}\"\ \|\ sort\ -u\ \|\ wc\ -l
239
[exit 0]

$ wc -c media/pendulum-01.png media/pendulum-02.png media/demo.mp4
 7581 media/pendulum-01.png
 7420 media/pendulum-02.png
43421 media/demo.mp4
58422 total
[exit 0]
```

### First writable-client retry on Docker’s default daemon

The initial writable client directory selected Docker’s default daemon. The container was cleaned up on that daemon, and the browser test used the original rootless daemon.

```text
$ docker image rm ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1
Error response from daemon: No such image: ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1
[exit 1]

$ just docker build -t stream
./script/build.sh "$@"
 Image cyc/gazebo-clean-64a2fa03:stream Building








(Reading database ... 5%
(Reading database ... 10%
(Reading database ... 15%
(Reading database ... 20%
(Reading database ... 25%
(Reading database ... 30%
(Reading database ... 35%
(Reading database ... 40%
(Reading database ... 45%
(Reading database ... 50%
(Reading database ... 55%
(Reading database ... 60%
(Reading database ... 65%
(Reading database ... 70%
(Reading database ... 75%
(Reading database ... 80%
(Reading database ... 85%
(Reading database ... 90%
(Reading database ... 95%
(Reading database ... 100%
(Reading database ... 137596 files and directories currently installed.)
(Reading database ... 5%
(Reading database ... 10%
(Reading database ... 15%
(Reading database ... 20%
(Reading database ... 25%
(Reading database ... 30%
(Reading database ... 35%
(Reading database ... 40%
(Reading database ... 45%
(Reading database ... 50%
(Reading database ... 55%
(Reading database ... 60%
(Reading database ... 65%
(Reading database ... 70%
(Reading database ... 75%
(Reading database ... 80%
(Reading database ... 85%
(Reading database ... 90%
(Reading database ... 95%
(Reading database ... 100%
(Reading database ... 137596 files and directories currently installed.)
(Reading database ... 5%
(Reading database ... 10%
(Reading database ... 15%
(Reading database ... 20%
(Reading database ... 25%
(Reading database ... 30%
(Reading database ... 35%
(Reading database ... 40%
(Reading database ... 45%
(Reading database ... 50%
(Reading database ... 55%
(Reading database ... 60%
(Reading database ... 65%
(Reading database ... 70%
(Reading database ... 75%
(Reading database ... 80%
(Reading database ... 85%
(Reading database ... 90%
(Reading database ... 95%
(Reading database ... 100%
(Reading database ... 137596 files and directories currently installed.)


(Reading database ... 5%
(Reading database ... 10%
(Reading database ... 15%
(Reading database ... 20%
(Reading database ... 25%
(Reading database ... 30%
(Reading database ... 35%
(Reading database ... 40%
(Reading database ... 45%
(Reading database ... 50%
(Reading database ... 55%
(Reading database ... 60%
(Reading database ... 65%
(Reading database ... 70%
(Reading database ... 75%
(Reading database ... 80%
(Reading database ... 85%
(Reading database ... 90%
(Reading database ... 95%
(Reading database ... 100%
(Reading database ... 138225 files and directories currently installed.)


(Reading database ... 5%
(Reading database ... 10%
(Reading database ... 15%
(Reading database ... 20%
(Reading database ... 25%
(Reading database ... 30%
(Reading database ... 35%
(Reading database ... 40%
(Reading database ... 45%
(Reading database ... 50%
(Reading database ... 55%
(Reading database ... 60%
(Reading database ... 65%
(Reading database ... 70%
(Reading database ... 75%
(Reading database ... 80%
(Reading database ... 85%
(Reading database ... 90%
(Reading database ... 95%
(Reading database ... 100%
(Reading database ... 142404 files and directories currently installed.)














 Image cyc/gazebo-clean-64a2fa03:stream Built
[exit 0]

$ just docker run -t stream -d
./script/run.sh "$@"
 Container gazebo-clean-64a2fa03-stream-1 Creating
 Container gazebo-clean-64a2fa03-stream-1 Created
 Container gazebo-clean-64a2fa03-stream-1 Starting
 Container gazebo-clean-64a2fa03-stream-1 Started
[session exit 143 during just docker run -t stream -d]

$ just docker stop
./script/stop.sh "$@"
 Container gazebo-clean-64a2fa03-stream-1 Stopping
 Container gazebo-clean-64a2fa03-stream-1 Stopped
 Container gazebo-clean-64a2fa03-stream-1 Removing
 Container gazebo-clean-64a2fa03-stream-1 Removed
{"timestamp":"2026-12-08T11:18:44.359418Z","severity_text":"INFO","severity_number":9,"body":"reclaim_scan","attributes":{"service.name":"reclaim","service.lang":"bash","code.filepath":"/tmp/claude-1000/s/679669791909/scratchpad/codex/rc1-gazebo/clean/.base/dist/script/docker/lib/project_reclaim.sh","code.lineno":791,"thread.id":"68","display":"scoped reclaim: 0 labelled network(s); keeping 0 whose checkout still exists, 0 with a container attached, 0 inside the 6h grace window; left alone 0 that record no readable checkout path and 0 whose age could not be read.","scanned":"0","live":"0","attached":"0","young":"0","unattributable":"0","age_unreadable":"0"}}
{"timestamp":"2026-12-08T11:18:44.450908Z","severity_text":"INFO","severity_number":9,"body":"reclaim_image_scan","attributes":{"service.name":"reclaim","service.lang":"bash","code.filepath":"/tmp/claude-1000/s/679669791909/scratchpad/codex/rc1-gazebo/clean/.base/dist/script/docker/lib/project_reclaim.sh","code.lineno":959,"thread.id":"68","display":"scoped reclaim: 0 labelled build image(s); keeping 0 whose checkout still exists and 0 inside the grace window; left alone 0 that record no readable checkout path.","scanned":"0","live":"0","young":"0","unattributable":"0"}}
[exit 0]

$ docker ps -a --filter name=gazebo-clean-64a2fa03 --format \{\{.Names\}\}\ \{\{.Image\}\}\ \{\{.Status\}\}
[exit 0]

$ docker image rm cyc/gazebo-clean-64a2fa03:stream ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1
Untagged: cyc/gazebo-clean-64a2fa03:stream
Deleted: sha256:88e6747955b62aa701c50e7b6955495750b30a6c7581ba7c98bbac0a42365c3b
Error response from daemon: No such image: ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1
[exit 1]
```

### Rootless test image cleanup

```text
$ docker image rm cyc/gazebo-clean-64a2fa03:stream ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1
Untagged: cyc/gazebo-clean-64a2fa03:stream
Deleted: sha256:b1def607f5285f6aa82f295ed0058fbb4f0d3458e6fd945821f59380f43ec899
Untagged: ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc1
Deleted: sha256:2cf4e5fe5f7d7f7a2d8fce52b332d52604a0c36c074d564f06330b9536347725
[exit 0]
```
