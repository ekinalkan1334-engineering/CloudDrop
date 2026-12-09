"""CloudDrop: Prometheus'un okuyabilecegi metin formatinda metrikler uretir."""


def render_metrics(status_counts: dict, total_bytes: int, queue_length: int, poison_length: int) -> str:
    lines = [
        "# HELP clouddrop_files Islenen dosya sayisi (duruma gore).",
        "# TYPE clouddrop_files gauge",
    ]
    for status in sorted(status_counts):
        lines.append(f'clouddrop_files{{status="{status}"}} {status_counts[status]}')
    lines += [
        "# HELP clouddrop_files_bytes Yuklenen dosyalarin toplam boyutu (bayt).",
        "# TYPE clouddrop_files_bytes gauge",
        f"clouddrop_files_bytes {total_bytes}",
        "# HELP clouddrop_queue_messages Kuyrukta bekleyen mesaj sayisi.",
        "# TYPE clouddrop_queue_messages gauge",
        f'clouddrop_queue_messages{{queue="uploads-queue"}} {queue_length}',
        f'clouddrop_queue_messages{{queue="uploads-queue-poison"}} {poison_length}',
    ]
    return "\n".join(lines) + "\n"
