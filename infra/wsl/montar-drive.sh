#!/bin/bash
# Mantém a pasta do Google Drive montada na WSL. Instalado por instalar.sh.
set -u
BASE=/mnt/clipscript
POINT=$BASE/drive
FOLDER=$(cat /etc/clipscript-drive)

mkdir -p "$POINT"
# A raiz da WSL é "private": sem um ponto compartilhado, o contêiner já aberto não percebe a montagem.
if ! mountpoint -q "$BASE"; then
  mount --bind "$BASE" "$BASE"
  mount --make-shared "$BASE"
fi

mountpoint -q "$POINT" && timeout 10 ls "$POINT" >/dev/null 2>&1 && exit 0

# O Google Drive reiniciado no Windows deixa a montagem antiga sem resposta.
mountpoint -q "$POINT" && umount -l "$POINT"
timeout 20 mount -t drvfs "$FOLDER" "$POINT" -o uid=1000,gid=1000 \
  || echo "Pasta indisponível: $FOLDER. O Google Drive está aberto no Windows?" >&2
# Termina sempre com 0: o Docker espera este serviço para iniciar.
exit 0
