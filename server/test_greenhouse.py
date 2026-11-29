"""Controllo sensore serra, senza chiavetta né MQTT: ./venv/bin/python test_greenhouse.py"""
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import db

# DB temporaneo: non tocca server/data/sensors.db
db.DB_PATH = Path(tempfile.mkdtemp()) / "test.db"

import app  # noqa: E402  (dopo aver spostato il DB: app.py chiama init_db)
import charts  # noqa: E402
import greenhouse  # noqa: E402

# messaggio di Zigbee2MQTT → ultimo valore in memoria
greenhouse.handle_payload(b'{"battery":100,"humidity":68.5,"linkquality":120,"temperature":21.3}')
assert greenhouse.latest["temperature"] == 21.3 and greenhouse.latest["humidity"] == 68.5
assert greenhouse.latest["battery"] == 100
# messaggio senza misure: ignorato, resta il valore di prima
greenhouse.handle_payload(b'{"battery":90}')
assert greenhouse.latest["temperature"] == 21.3

# valore recente → salvato; vecchio di più di 3 ore → scartato
assert greenhouse.save_latest() is True
assert greenhouse.save_latest(now=datetime.now(timezone.utc) + timedelta(hours=4)) is False
assert len(db.get_readings("greenhouse_readings", "today")) == 1

db.insert_greenhouse_reading(19.8, 74.0, 97)
client = app.app.test_client()
data = client.get("/api/data?period=today").get_json()
assert [r["temperature"] for r in data["greenhouse"]] == [21.3, 19.8]
latest_rows = client.get("/api/latest").get_json()["greenhouse"]
assert [r["battery"] for r in latest_rows] == [97, 100]
assert "Serra" in client.get("/kindle").get_data(as_text=True)
assert charts.render_chart("greenhouse").startswith(b"\x89PNG")
assert client.get("/chart/greenhouse.png").status_code == 200

# avviso batteria: una volta sola sotto il 15%, si riarma sopra il 30%
sent = []
greenhouse.window_alert.send_telegram_message = sent.append
for level in (40, 14, 13, 16, 14):
    greenhouse.check_battery(level)
assert len(sent) == 1 and "14%" in sent[0]
greenhouse.check_battery(100)  # pile cambiate
greenhouse.check_battery(10)
assert len(sent) == 2

print("OK: sensore serra")
