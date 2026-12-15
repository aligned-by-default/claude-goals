#!/bin/bash
# Deploy to the goals-demo VM (us-east4-a, static IP 136.107.220.6): code + systemd unit. Caddy (/etc/caddy/Caddyfile) serves HTTPS on https://136-107-220-6.sslip.io. Usage: ./deploy.sh [first]
set -e
cd "$(dirname "$0")"
VM=goals-demo; Z=us-east4-a; INV=$(cat .invite)
python3 web/build.py >/dev/null
tar czf /tmp/goals-live.tgz server web/index.html web/app.html video
gcloud compute scp --zone=$Z --internal-ip /tmp/goals-live.tgz $VM:/tmp/ >/dev/null
if [ "$1" = "first" ]; then
  gcloud compute scp --zone=$Z --internal-ip ~/.config/anthropic/api_key $VM:/tmp/k >/dev/null
fi
gcloud compute ssh $VM --zone=$Z --internal-ip --command="set -e; U=\$(whoami); mkdir -p ~/goals-live ~/goals-data; tar xzf /tmp/goals-live.tgz -C ~/goals-live; rm /tmp/goals-live.tgz
if [ -f /tmp/k ]; then umask 077; printf 'ANTHROPIC_API_KEY=%s\nWS_CAP_USD=2\nGLOBAL_CAP_USD=15\n' \"\$(cat /tmp/k)\" > ~/.goals.env; rm /tmp/k; fi
sudo tee /etc/systemd/system/goals.service >/dev/null <<UNIT
[Unit]
Description=Claude Goals live demo
After=network-online.target
[Service]
User=\$U
EnvironmentFile=/home/\$U/.goals.env
ExecStart=/home/\$U/venv/bin/python /home/\$U/goals-live/server/app.py --host 127.0.0.1 --port 8080 --data /home/\$U/goals-data --invite $INV
Restart=always
[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload; sudo systemctl enable -q goals; sudo systemctl restart goals
systemctl is-active goals caddy
sleep 2; curl -s localhost:8080/healthz; echo
echo https://136-107-220-6.sslip.io"
