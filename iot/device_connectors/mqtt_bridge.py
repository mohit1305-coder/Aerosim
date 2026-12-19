"""Standalone MQTT-to-AeroSim HTTP telemetry bridge for Mosquitto brokers."""

from __future__ import annotations

import json
import os

import httpx
import paho.mqtt.client as mqtt

MQTT_HOST = os.getenv("MQTT_BROKER_HOST", "localhost")
MQTT_PORT = int(os.getenv("MQTT_BROKER_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC_PREFIX", "aerosim/telemetry") + "/#"
AEROSIM_API = os.getenv("AEROSIM_API_URL", "http://localhost:8000/api/v1")
AEROSIM_TOKEN = os.getenv("AEROSIM_INGEST_TOKEN", "")


def on_connect(client: mqtt.Client, userdata, flags, reason_code, properties=None):
    print(f"[AeroSim MQTT] Connected to {MQTT_HOST}:{MQTT_PORT} (rc={reason_code})")
    client.subscribe(MQTT_TOPIC)


def on_message(client: mqtt.Client, userdata, msg: mqtt.MQTTMessage):
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
        headers = {"Authorization": f"Bearer {AEROSIM_TOKEN}"} if AEROSIM_TOKEN else {}
        httpx.post(f"{AEROSIM_API}/telemetry", json=payload, headers=headers, timeout=5.0)
    except Exception as exc:
        print(f"[AeroSim MQTT] Forward failed for {msg.topic}: {exc}")


def run_bridge() -> None:
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
    client.loop_forever()


if __name__ == "__main__":
    run_bridge()
