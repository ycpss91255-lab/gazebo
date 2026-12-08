# 0002 · Viewer delivery through a pinned image

The detached stream post-run hook starts
`ghcr.io/ycpss91255-lab/gazebo_web_viewer:0.1.0-rc2` and post-stop removes the
matching project viewer. This lets the two repositories release their
respective protocol server and browser client independently. Use
`GZ_VIEWER_IMAGE` to test a new viewer or use a locally built release
candidate. The browser renders the scene from Gazebo WebSocket messages.
