#!/bin/bash
# Uso: sudo infra/wsl/instalar.sh 'G:\Meu Drive\CSPrompts'
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Execute com sudo." >&2; exit 1; }
[ $# = 1 ] || { echo "Informe a pasta do Windows: sudo $0 'G:\\Meu Drive\\CSPrompts'" >&2; exit 1; }

# O terminal da WSL não vê as montagens do systemd, que são as que o Docker usa.
in_system() { nsenter --target 1 --mount -- "$@"; }

printf '%s\n' "$1" > /etc/clipscript-drive
install -D -m 755 "$(dirname "$0")/montar-drive.sh" /usr/local/lib/clipscript/montar-drive.sh

cat > /etc/systemd/system/clipscript-drive.service <<'UNIT'
[Unit]
Description=Pasta do Google Drive para o ClipScript
# O ponto precisa estar compartilhado antes de os contêineres iniciarem.
Before=docker.service

[Service]
Type=oneshot
ExecStart=/usr/local/lib/clipscript/montar-drive.sh

[Install]
WantedBy=docker.service
UNIT

cat > /etc/systemd/system/clipscript-drive.timer <<'UNIT'
[Unit]
Description=Confere a pasta do Google Drive a cada minuto

[Timer]
OnBootSec=10s
OnUnitActiveSec=1min

[Install]
WantedBy=timers.target
UNIT

# Sem isto, a pasta de uma instalação anterior continuaria montada.
if in_system mountpoint -q /mnt/clipscript/drive; then in_system umount -l /mnt/clipscript/drive; fi

systemctl daemon-reload
systemctl enable clipscript-drive.service
systemctl enable --now clipscript-drive.timer
systemctl start clipscript-drive.service

in_system mountpoint -q /mnt/clipscript/drive || { echo "A pasta não foi montada. Veja: journalctl -u clipscript-drive" >&2; exit 1; }
echo "Pasta montada em /mnt/clipscript/drive:"
in_system ls /mnt/clipscript/drive
