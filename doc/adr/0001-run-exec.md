# 0001 · Idle containers and exec workloads

The GUI, headless, and stream stages start with `sleep infinity` and use
the base init process to reap children. Operators can start, stop, and
replace a simulation within the same container. Use `just docker run`
to create the infrastructure, `just docker exec … gz-up …` for a quick
world, and `just run scene` for a managed driver. Readiness comes from
Gazebo services and advancing simulation time.
