FROM ubuntu:22.04


RUN apt-get update && apt-get install -y \
ca-certificates curl git build-essential unzip \
&& rm -rf /var/lib/apt/lists/*


# Minimal base layer; you can add common CLI here if desired.