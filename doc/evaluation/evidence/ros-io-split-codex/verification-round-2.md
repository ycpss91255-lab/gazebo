# Independent round-2 verification

The verifier reported these results on core.cyc-nuc-003. The figures and excerpt below come from the review.

- Rebuilding the same `Dockerfile.ros-free` with `--no-cache` took 11m 06.7s wall time. The main apt step took 577 s.
- With the WebsocketServer and schema shim preloaded, `gz launch` segfaulted during SIGINT teardown in 2 of 5 ROS-free stream runs. The launcher suppressed the child failure, and `stream-shutdown` still reported exit 0.
- Reported excerpt: `script/gz-up.sh: line 234: Segmentation fault (core dumped) ... gz launch`
