"""render_metrics fonksiyonunun testleri."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "functions"))
from metrics import render_metrics  # noqa: E402


def test_metrics_contain_counts_and_queues():
    text = render_metrics({"processed": 2, "skipped": 1}, 215177, 3, 0)
    assert 'clouddrop_files{status="processed"} 2' in text
    assert 'clouddrop_files{status="skipped"} 1' in text
    assert "clouddrop_files_bytes 215177" in text
    assert 'clouddrop_queue_messages{queue="uploads-queue"} 3' in text
    assert 'clouddrop_queue_messages{queue="uploads-queue-poison"} 0' in text


def test_metrics_end_with_newline():
    assert render_metrics({}, 0, 0, 0).endswith("\n")
