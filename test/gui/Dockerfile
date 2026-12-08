ARG GUI_IMAGE=gazebo:gui
FROM ${GUI_IMAGE}
USER root
RUN apt-get update && apt-get install -y --no-install-recommends \
        imagemagick libgl1-mesa-dri python3-pil python3-pytest x11-utils xauth xdotool xvfb \
    && rm -rf /var/lib/apt/lists/*
ARG RUN_USER=user
USER ${RUN_USER}
