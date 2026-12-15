FROM ros:humble-ros-base

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
        ros-humble-realsense2-camera \
        ros-humble-rqt-image-view \
        ros-humble-rosbag2-storage-mcap \
    && rm -rf /var/lib/apt/lists/*

# Qt over X11 from inside a container
ENV QT_X11_NO_MITSHM=1

COPY docker/ /opt/rs_tools/
RUN chmod +x /opt/rs_tools/*.sh

WORKDIR /bags
CMD ["bash"]
