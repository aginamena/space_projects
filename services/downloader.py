from pathlib import Path
from services.clients import dds_client
from core.database import Database
from config.settings import DOWNLOAD_DIRECTORY

class DownloadService:
    def __init__(self, api=None, db=None):
        self.api = api or dds_client()
        self.db = db or Database()

    def download(self, collection, item_id, folder=None):
        if not collection or not item_id:
            raise ValueError("Both collection ID and item UUID are required.")
        out = Path(folder or DOWNLOAD_DIRECTORY).resolve()
        out.mkdir(parents=True, exist_ok=True)
        try:
            info = self.api.get_item(collection, item_id)
            if not info:
                raise RuntimeError("DDS returned no item information.")
            self.api.download_item(str(out))
            self.db.log_download(item_id, collection, out, "completed", "DDS download call returned.")
            return info
        except Exception as exc:
            self.db.log_download(item_id, collection, out, "failed", str(exc))
            raise
