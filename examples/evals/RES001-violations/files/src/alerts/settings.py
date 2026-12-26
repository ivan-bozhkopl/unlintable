from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    kafka_servers: str = "kafka.example.com:9092"
    alerts_topic: str = "alerts"
    sms_url: str = "https://sms.example.com/messages"
    send_timeout_seconds: float = 5.0


settings = Settings()
