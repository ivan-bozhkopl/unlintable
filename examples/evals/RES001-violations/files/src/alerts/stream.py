"""Publish alerts to Kafka."""
import json

from confluent_kafka import Producer

from alerts.settings import settings

_producer = Producer({"bootstrap.servers": settings.kafka_servers})


def publish(alert: dict) -> None:
    _producer.produce(settings.alerts_topic, json.dumps(alert).encode())
    _producer.flush()
