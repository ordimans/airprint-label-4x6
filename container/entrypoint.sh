#!/bin/bash
# AirPrint announcement (dbus + avahi), print server (ippeveprinter) and template editor. If one of the first three stops, the container
# stops and Docker starts it again.
rm -f /run/dbus/pid /run/avahi-daemon/pid
mkdir -p /run/dbus /spool /data/templates
mkdir -p -m 700 /data/tls
[ "$MODE" = print ] && rm -rf /data/test-output      # test pictures show addresses
HOST=$(hostname)
# ippeveprinter only listens on the addresses of its name and wants one IPv4 and one IPv6 address
IP=$(getent ahostsv4 "$HOST" | awk 'NR == 1 {print $1}')
printf '%s %s.local\n::1 %s.local\n' "$IP" "$HOST" "$HOST" >> /etc/hosts
echo "multi off" > /etc/host.conf      # otherwise ::1 is also returned as 127.0.0.1, first
sed "s/@HOST@/$HOST/" /etc/avahi/avahi-daemon.conf.in > /etc/avahi/avahi-daemon.conf
python /app/ipp_attributes.py > /run/printer.conf || exit 1

dbus-daemon --system --nofork --nopidfile &
until [ -S /run/dbus/system_bus_socket ]; do sleep 0.2; done
avahi-daemon --no-chroot &
sleep 5
# iPhones need TLS: the self-signed certificate is made at the first start and kept in the volume, so that it stays the same
ippeveprinter -K /data/tls -r _universal -a /run/printer.conf -p 631 -n "$HOST.local" -d /spool -c /app/print_job.sh \
  "${PRINTER_NAME:-Label 4x6}" > >(sed -u 's#/spool/[^"]*#(document)#g') 2>&1 &     # no document names in the log
services=($(jobs -p))
if [ "${WEB:-on}" != off ]; then
  (while true; do python /app/web.py; sleep 5; done) &       # the editor may stop without stopping the printer
fi
trap 'kill $(jobs -p) 2>/dev/null; exit 0' TERM INT
wait -n "${services[@]}"
echo "A service has stopped, the container restarts"
exit 1
