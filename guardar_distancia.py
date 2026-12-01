
import csv
import os
import subprocess
import time
from datetime import datetime
from pathlib import Path

import mariadb
import paho.mqtt.client as mqtt

# ---------- MQTT ----------
MQTT_HOST = "127.0.0.1"
MQTT_PORT = 1883
MQTT_USER = "sensor_receptor"
MQTT_PASSWORD = os.environ["MQTT_PASSWORD"]
MQTT_TOPIC = "sensor/distancia"

# ---------- MARIADB ----------
DB = {
    "host": "localhost",
    "port": 3306,
    "user": "sensor_app",
    "password": os.environ["DB_PASSWORD"],
    "database": "sensor_distancia"
}

# ---------- CSV Y GOOGLE DRIVE ----------
PROJECT_DIR = Path.home() / "ProyectoSensor"

CSV_PATH = PROJECT_DIR / "datos" / "distancias.csv"

CSV_BATCH_DIR = PROJECT_DIR / "datos" / "lotes"

DRIVE_DESTINATION = "DriveSensor:ProyectoSensor"

UPLOAD_INTERVAL = 60

MAX_CSV = 5

mediciones_bloque = []

db = None
CSV_BATCH_DIR.mkdir(parents=True, exist_ok=True)


def conectar_db():
    return mariadb.connect(**DB)


def preparar_csv():
    if not CSV_PATH.exists() or CSV_PATH.stat().st_size == 0:
        with CSV_PATH.open("w", newline="", encoding="utf-8") as archivo:
            writer = csv.writer(archivo)
            writer.writerow(["fecha_hora", "distancia_cm"])


def guardar_medicion(distancia):
    global db

    if not 0 <= distancia <= 400:
        print(f"Medición fuera de rango: {distancia}")
        return

    fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    try:
        if db is None or not db.open:
            db = conectar_db()

        cursor = db.cursor()
        cursor.execute(
            "INSERT INTO lecturas (distancia_cm) VALUES (?)",
            (distancia,)
        )
        db.commit()
        cursor.close()

        with CSV_PATH.open("a", newline="", encoding="utf-8") as archivo:
            writer = csv.writer(archivo)
            writer.writerow([fecha, f"{distancia:.1f}"])

        print(f"Guardado en MariaDB y CSV: {fecha} | {distancia:.1f} cm")

    except mariadb.Error as error:
        print(f"Error al guardar en MariaDB: {error}")

        if db is not None:
            try:
                db.close()
            except mariadb.Error:
                pass
            db = None


def al_conectar(client, userdata, flags, reason_code, properties):
    if reason_code.is_failure:
        print(f"Error de conexión MQTT: {reason_code}")
    else:
        print("Conectado al broker MQTT")
        client.subscribe(MQTT_TOPIC)
        print(f"Escuchando tópico: {MQTT_TOPIC}")

#control de lecturas: maximo 5 por minuto
minuto_actual = None
mediciones_en_minuto = 0


def al_recibir(client, userdata, msg):
    global mediciones_bloque

    try:
        texto = msg.payload.decode("utf-8").strip()
        distancia = float(texto)

        if not 0 <= distancia <= 400:
            print(f"Medición fuera de rango: {distancia}")
            return

        fecha = datetime.now()

        # Guardar cada promedio recibido en MariaDB
        # y en el historial CSV existente.
        guardar_medicion(distancia)

        # Acumular una lectura promedio por minuto.
        mediciones_bloque.append({
            "fecha_hora": fecha.strftime("%Y-%m-%d %H:%M:%S"),
            "distancia_cm": distancia
        })

        print(
            f"Lectura {len(mediciones_bloque)}/5 del bloque: "
            f"{distancia:.2f} cm"
        )

        # Al completar cinco minutos, crear un CSV.
        if len(mediciones_bloque) == 5:
            crear_csv_lote()

    except (ValueError, UnicodeDecodeError):
        print(f"Mensaje no numérico ignorado: {msg.payload!r}")

def crear_csv_lote():
    global mediciones_bloque

    if len(mediciones_bloque) != 5:
        return

    fecha_archivo = datetime.now().strftime("%Y%m%d_%H%M%S")

    nombre = f"mediciones_{fecha_archivo}.csv"

    ruta = CSV_BATCH_DIR / nombre

    try:
        with ruta.open("w", newline="", encoding="utf-8") as archivo:
            writer = csv.writer(archivo)

            writer.writerow(["fecha_hora", "distancia_cm"])

            for medicion in mediciones_bloque:
                writer.writerow([
                    medicion["fecha_hora"],
                    f'{medicion["distancia_cm"]:.2f}'
                ])

        print(f"\nCSV creado: {ruta}")
        print("Contiene cinco promedios de cinco minutos.")

        # Vaciar el bloque después de crear correctamente el archivo.
        mediciones_bloque = []

        # Intentar subirlo inmediatamente.
        subir_drive()

    except OSError as error:
        print(f"Error al crear CSV: {error}")


def subir_drive():
    if not CSV_BATCH_DIR.exists():
        return

    print("Subiendo CSV de mediciones a Google Drive...")

    try:
        resultado = subprocess.run(
            [
                "rclone",
                "copy",
                str(CSV_BATCH_DIR),
                DRIVE_DESTINATION
            ],
            capture_output=True,
            text=True,
            timeout=120
        )

        if resultado.returncode != 0:
            print("Error de rclone:", resultado.stderr.strip())
            return

        print("Subida de CSV completada.")

        # Consultar los CSV existentes en Google Drive.
        listado = subprocess.run(
            [
                "rclone",
                "lsf",
                DRIVE_DESTINATION,
                "--files-only"
            ],
            capture_output=True,
            text=True,
            timeout=60
        )

        if listado.returncode != 0:
            print("No se pudo consultar el contenido de Drive.")
            return

        archivos_drive = sorted([
            nombre.strip()
            for nombre in listado.stdout.splitlines()
            if nombre.strip().startswith("mediciones_")
            and nombre.strip().endswith(".csv")
        ])

        # Eliminar los CSV remotos más antiguos.
        for nombre in archivos_drive[:-MAX_CSV]:
            eliminar = subprocess.run(
                [
                    "rclone",
                    "deletefile",
                    f"{DRIVE_DESTINATION}/{nombre}"
                ],
                capture_output=True,
                text=True,
                timeout=60
            )

            if eliminar.returncode == 0:
                print(f"CSV antiguo eliminado de Drive: {nombre}")
            else:
                print(f"No se pudo eliminar de Drive: {nombre}")

        # Mantener también cinco archivos locales como máximo.
        archivos_locales = sorted(
            CSV_BATCH_DIR.glob("mediciones_*.csv")
        )

        for archivo in archivos_locales[:-MAX_CSV]:
            try:
                archivo.unlink()
                print(f"CSV local antiguo eliminado: {archivo.name}")
            except OSError as error:
                print(f"Error eliminando {archivo.name}: {error}")

        print("Limpieza de CSV finalizada.")

    except (OSError, subprocess.TimeoutExpired) as error:
        print(f"Error al subir CSV: {error}")


def main():
    preparar_csv()

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id="python-sensor-receptor"
    )

    client.username_pw_set(MQTT_USER, MQTT_PASSWORD)
    client.on_connect = al_conectar
    client.on_message = al_recibir
    client.reconnect_delay_set(min_delay=1, max_delay=30)

    print("Iniciando receptor de distancia...")

    try:
        client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
        client.loop_start()

        siguiente_subida = time.monotonic() + UPLOAD_INTERVAL

        while True:
            time.sleep(1)

            if time.monotonic() >= siguiente_subida:
                subir_drive()
                siguiente_subida = time.monotonic() + UPLOAD_INTERVAL

    except KeyboardInterrupt:
        print("\nDeteniendo el programa...")

    except (OSError, mqtt.MqttError) as error:
        print(f"Error de conexión MQTT: {error}")

    finally:
        client.disconnect()
        client.loop_stop()
        subir_drive()

        if db is not None:
            db.close()


if __name__ == "__main__":
    main()
DB = {
    "host": "localhost",
    "port": 3306,
    "user": "sensor_app",
    "password": os.environ["DB_PASSWORD"],
    "database": "sensor_distancia"
}
