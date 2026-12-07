"""CloudDrop: uploads-queue'ya mesaj dustugunde otomatik calisan Function."""
import json
import logging

import azure.functions as func

app = func.FunctionApp()


@app.queue_trigger(arg_name="msg", queue_name="uploads-queue", connection="AzureWebJobsStorage")
def process_upload(msg: func.QueueMessage) -> None:
    data = json.loads(msg.get_body().decode("utf-8"))
    logging.info("Yeni dosya geldi: %s (%s bayt)", data["blob"], data["size"])
