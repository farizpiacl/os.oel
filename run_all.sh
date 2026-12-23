#!/bin/bash
set -e
chmod +x "$0"
make
chmod +x ./niit_os
# Each module is selected through the menu; input is redirected from files.
printf "1\n0\n" | ./niit_os jobs.txt > scheduling.log 2> errors.log
printf "2\n0\n" | ./niit_os jobs.txt > threading.log 2>> errors.log
printf "3\n0\n" | ./niit_os jobs.txt > deadlock.log 2>> errors.log
printf "4\n0\n" | ./niit_os jobs.txt > memory_disk.log 2>> errors.log
grep "Average Waiting Time" scheduling.log | sort -k5,5n | awk '{print}' | wc -l > summary.txt
# Background process demonstration
./niit_os jobs.txt </dev/null > background.log 2>> errors.log &
pid=$!
echo "Background PID: $pid"
ps -o pid=,stat=,cmd= -p "$pid" || true
kill "$pid" 2>/dev/null || true
wait "$pid" 2>/dev/null || status=$?
echo "Background exit status: ${status:-0}"
chmod 640 *.log summary.txt
ls -l *.log summary.txt
