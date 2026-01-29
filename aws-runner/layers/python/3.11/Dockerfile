FROM ubuntu:22.04


ARG PY=3.11
RUN apt-get update && apt-get install -y \
python${PY} python3-pip python3-venv \
&& rm -rf /var/lib/apt/lists/*


# Create a snapshot folder for site-packages to be tarred by the build script
RUN python${PY} -m pip install --no-cache-dir --upgrade pip setuptools wheel \
&& mkdir -p /opt/python${PY}/site-packages \
&& python${PY} - <<'PY'
import site, pathlib, sys
sp = pathlib.Path(site.getsitepackages()[0])
pathlib.Path('/opt/python3.11/site-packages').mkdir(parents=True, exist_ok=True)
print('site-packages at', sp)
PY