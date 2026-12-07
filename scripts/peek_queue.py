"""CloudDrop: Kuyruktaki mesajlari silmeden gosterir."""
from azure.storage.queue import QueueClient, TextBase64DecodePolicy

from upload import CONNECTION_STRING, QUEUE_NAME

queue = QueueClient.from_connection_string(
    CONNECTION_STRING, QUEUE_NAME, message_decode_policy=TextBase64DecodePolicy()
)
messages = queue.peek_messages(max_messages=32)
print(f"Kuyrukta {len(messages)} mesaj var:")
for m in messages:
    print(f"  - {m.content}")
