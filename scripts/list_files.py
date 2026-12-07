"""CloudDrop: Function'in isledigi dosyalari Table Storage'dan listeler."""
from azure.data.tables import TableServiceClient

from upload import CONNECTION_STRING

table = TableServiceClient.from_connection_string(CONNECTION_STRING).get_table_client("files")
for e in table.list_entities():
    print(f"- {e['RowKey']}: {e['status']} | {e['size']} bayt | thumbnail: {e.get('thumbnail', '-')}")
