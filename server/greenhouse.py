"""Sensore serra (Sonoff Zigbee) letto via Zigbee2MQTT → MQTT.

Il sensore manda i dati quando cambiano, non a orari fissi: qui teniamo in
memoria l'ultimo valore ricevuto e lo salviamo nel DB ogni 30 minuti.
"""
import json
import os
from datetime import datetime, timedelta, timezone

import paho.mqtt.client as mqtt

import db
import window_alert

# "serra" è il nome dato al sensore nell'interfaccia di Zigbee2MQTT
TOPIC = "zigbee2mqtt/serra"
SAVE_INTERVAL_MINUTES = 30
# oltre questa età l'ultimo valore non si salva (sensore muto, batteria
# scarica...): meglio un buco nel grafico che una linea piatta finta
MAX_AGE = timedelta(hours=3)

# avviso Telegram batteria scarica: una volta sola sotto LOW_BATTERY; si
# riarma solo sopra BATTERY_OK (pile cambiate), così un valore che oscilla
# attorno al 15% non manda un messaggio a ogni salvataggio
LOW_BATTERY = 15
BATTERY_OK = 30

latest = {}  # {"temperature", "humidity", "battery", "received_at"}
# ponytail: in memoria, dopo un riavvio del container l'avviso può ripartire una volta
battery_alert_sent = False


def handle_payload(payload):
    """Aggiorna `latest` da un messaggio JSON di Zigbee2MQTT."""
    try:
        data = json.loads(payload)
        temperature = float(data["temperature"])
        humidity = float(data["humidity"])
    except (ValueError, KeyError, TypeError):
        # messaggi senza misure (es. solo batteria) o non validi: ignorati
        return
    # batteria (%): non sempre presente nel messaggio, si tiene l'ultima nota
    battery = data.get("battery", latest.get("battery"))
    latest.update(temperature=temperature, humidity=humidity, battery=battery,
                  received_at=datetime.now(timezone.utc))


def save_latest(now=None):
    """Salva l'ultimo valore nel DB se abbastanza recente. True se salvato."""
    now = now or datetime.now(timezone.utc)
    if not latest or now - latest["received_at"] > MAX_AGE:
        print("[serra] nessun dato recente dal sensore, salto")
        return False
    db.insert_greenhouse_reading(latest["temperature"], latest["humidity"], latest["battery"])
    print(f"[serra] salvato: {latest['temperature']} °C, {latest['humidity']} %")
    check_battery(latest["battery"])
    return True


def check_battery(battery):
    """Manda l'avviso Telegram quando la batteria scende sotto LOW_BATTERY."""
    global battery_alert_sent
    if battery is None:
        return
    if battery < LOW_BATTERY and not battery_alert_sent:
        window_alert.send_telegram_message(
            f"🔋 Batteria del sensore serra al {round(battery)}%: da cambiare presto")
        battery_alert_sent = True
    elif battery >= BATTERY_OK:
        battery_alert_sent = False


def _on_connect(client, userdata, flags, reason_code, properties):
    # iscrizione qui (non una volta sola) così si ripete dopo ogni riconnessione
    print(f"[serra] connesso a MQTT ({reason_code})")
    client.subscribe(TOPIC)


def _on_message(client, userdata, msg):
    handle_payload(msg.payload)


def start(scheduler):
    """Avvia il client MQTT in background e il salvataggio ogni 30 minuti."""
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = _on_connect
    client.on_message = _on_message
    # asincrono: se Mosquitto non c'è ancora, paho riprova da solo senza
    # bloccare Flask
    client.connect_async(os.environ.get("MQTT_HOST", "localhost"), 1883)
    client.loop_start()
    scheduler.add_job(save_latest, "interval", minutes=SAVE_INTERVAL_MINUTES)
    return client
