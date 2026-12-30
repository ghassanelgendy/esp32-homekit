#!/bin/sh
LOG=/var/mobile/ipod_control_server.log
while true; do
    # keep one old copy; checked on each server start
    if [ -f $LOG ] && [ `wc -c < $LOG` -gt 1048576 ]; then mv -f $LOG $LOG.1; fi
    su - mobile -c "/usr/bin/python -u /usr/bin/ipod_control_server.py >> $LOG 2>&1"
    echo "`date` server exited, restarting" >> $LOG
    chown mobile $LOG
    sleep 2
done
