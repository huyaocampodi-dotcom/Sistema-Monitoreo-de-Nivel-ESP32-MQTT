# Sistema de Monitoreo de Nivel con ESP32

Sistema de monitoreo de nivel mediante un Sensor Ultrasónico Impermeable Jsn-sr04t, Arduino conectado a un ESP32.

Las mediciones se transmiten mediante MQTT a un servidor Ubuntu para su procesamiento, almacenamiento y visualización.

## Arquitectura

ESP32 + Sensor Ultrasónico Impermeable Jsn-sr04t, Arduino → Mosquitto (MQTT) → Python → MariaDB → Grafana

El sistema también contempla archivos CSV, respaldos SQL y almacenamiento remoto mediante rclone y Google Drive.

## Hardware

- ESP32.
- Sensor Ultrasónico Impermeable Jsn-sr04t, Arduino.

## Tecnologías

- Ubuntu Server.
- Python.
- Eclipse Mosquitto.
- MariaDB.
- Grafana.
- rclone.
- Google Drive.

## Archivos del proyecto

| Archivo | Descripción |
|---|---|
| `guardar_distancia.py` | Recibe mediciones MQTT y las almacena en MariaDB. |
| `respaldo_sql.sh` | Realiza respaldos de la base de datos. |
| `.env.example` | Plantilla de variables de entorno. |
| `requirements.txt` | Dependencias de Python. |
| `LICENSE` | Licencia MIT. |

## Requisitos

- Python 3.
- Broker MQTT Mosquitto.
- Servidor MariaDB.
- Grafana.
- rclone (opcional, para respaldos remotos).

## Instalación

Clonar el repositorio:

```bash
git clone URL_DEL_REPOSITORIO
cd Sistema-Monitoreo-de-Nivel-ESP32-MQTT
```

## Configuración

Configura las variables de entorno MQTT_PASSWORD y DB_PASSWORD con las credenciales correspondientes. No publiques contraseñas reales.

## Ejecución

Una vez configurados los servicios y las variables de entorno:

    python guardar_distancia.py

## Respaldos

El script respaldo_sql.sh permite realizar respaldos de MariaDB. Se requiere configurar el acceso mediante un archivo protegido.

## Visualización

Grafana permite consultar y visualizar las mediciones almacenadas en MariaDB.

## Licencia

Este proyecto utiliza la licencia MIT. Consulta el archivo LICENSE para conocer sus términos.
