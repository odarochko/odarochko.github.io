#!/usr/bin/env bash
# rviz_rec.sh start|stop NAME : record the Xvfb display :99 (in the capture container) to /out/NAME.mp4
case $1 in
  xvfb)
    docker exec website_capture rm -f /tmp/.X99-lock /tmp/.X11-unix/X99
    docker exec -d website_capture Xvfb :99 -screen 0 3200x1400x24 -nolisten tcp
    sleep 1 ;;
  start)
    # the largest top-level window is RViz: record just its rectangle
    GEOM=$(docker exec website_capture bash -c "DISPLAY=:99 xwininfo -root -children | grep -E '[0-9]+x[0-9]+\+' | sed -E 's/.* ([0-9]+)x([0-9]+)\+(-?[0-9]+)\+(-?[0-9]+).*/\1 \2 \3 \4/' | sort -k1,1nr | head -1")
    read W H X Y <<< "$GEOM"; W=$((W/2*2)); H=$((H/2*2))
    echo "recording window ${W}x${H}+${X}+${Y}"
    docker exec -d website_capture bash -c "ffmpeg -y -loglevel error -f x11grab -framerate 10 -video_size ${W}x${H} -i :99+${X},${Y} \
      -c:v libx264 -preset veryfast -crf 18 -pix_fmt yuv420p /out/$2.mp4 > /out/$2.ffmpeg.log 2>&1" ;;
  stop)
    docker exec website_capture pkill -INT -x ffmpeg; sleep 3
    docker exec website_capture chown -R 1000:1000 /out ;;
  shot)
    docker exec website_capture bash -c "ffmpeg -y -loglevel error -f x11grab -video_size 3200x1400 -i :99 -frames:v 1 /out/$2.png; chown 1000:1000 /out/$2.png" ;;
esac
