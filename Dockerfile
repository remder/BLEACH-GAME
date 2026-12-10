
FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive
ENV DISPLAY=:0

RUN apt-get update && apt-get install -y \
    python3 python3-tk xvfb x11vnc \
    novnc websockify fluxbox \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . /app

EXPOSE 10000

CMD ["bash", "-lc", "Xvfb :0 -screen 0 1280x800x24 & sleep 2; fluxbox & x11vnc -display :0 -forever -shared -passwd \"$VNC_PASSWORD\" -rfbport 5900 -listen 127.0.0.1 & websockify --web=/usr/share/novnc 0.0.0.0:${PORT:-10000} 127.0.0.1:5900 & python3 /app/bleach_zanpakuto_game-v5.py"]
