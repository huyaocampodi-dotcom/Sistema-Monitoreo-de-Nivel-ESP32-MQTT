
#!/bin/bash
set -Eeuo pipefail

BASE="/home/hugo/ProyectoSensor"
DESTINO="$BASE/respaldos"
ARCHIVO="sensor_distancia_$(date +%Y-%m-%d_%H-%M-%S).sql"
TEMP="$DESTINO/$ARCHIVO.tmp"
FINAL="$DESTINO/$ARCHIVO"
DRIVE="DriveSensor:ProyectoSensor/respaldos"

mkdir -p "$DESTINO"

echo "[$(date)] Iniciando respaldo SQL..."

# Generar el respaldo local
mariadb-dump \
  --defaults-extra-file="${MYSQL_DEFAULTS_FILE:-$HOME/.my.cnf}" \
  --single-transaction \
  --skip-lock-tables \
  --databases sensor_distancia > "$TEMP"

# Verificar que el archivo tenga contenido
test -s "$TEMP"

# Publicar el archivo con su nombre definitivo
mv "$TEMP" "$FINAL"

echo "Respaldo local creado: $FINAL"

# Enviar el respaldo a Google Drive
rclone copy "$FINAL" "$DRIVE" --retries 3

echo "Respaldo enviado a Google Drive: $DRIVE/$ARCHIVO"
echo "[$(date)] Proceso finalizado correctamente."
