# Windows Python under wine, to build the .exe with PyInstaller on Linux.
FROM ubuntu:24.04
ARG PYTHON_VERSION=3.12.10
ARG UID=1000
ARG GID=1000
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl unzip wine64 xvfb xauth \
    && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL -o /tmp/python.zip "https://www.nuget.org/api/v2/package/python/${PYTHON_VERSION}" \
    && unzip -q /tmp/python.zip -d /tmp/python \
    && mv /tmp/python/tools /opt/winpy && rm -rf /tmp/python /tmp/python.zip
RUN if getent passwd ${UID} >/dev/null; then userdel "$(getent passwd ${UID} | cut -d: -f1)"; fi \
    && (getent group ${GID} >/dev/null || groupadd -g ${GID} builder) \
    && useradd -m -u ${UID} -g ${GID} builder \
    && chown -R ${UID}:${GID} /opt/winpy
USER builder
ENV WINEPREFIX=/home/builder/.wine WINEARCH=win64 WINEDEBUG=-all \
    WINEDLLOVERRIDES="mscoree,mshtml="
RUN xvfb-run -a /usr/lib/wine/wine64 wineboot -u && /usr/lib/wine/wineserver64 -w
RUN /usr/lib/wine/wine64 'Z:\opt\winpy\python.exe' -m pip install --no-warn-script-location pyinstaller \
    && /usr/lib/wine/wineserver64 -w
WORKDIR /work
