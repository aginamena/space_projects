import json, sqlite3
from datetime import datetime, timezone
from config.settings import DATABASE_PATH

class Database:
    def __init__(self, path=None):
        self.path = str(path or DATABASE_PATH)
        self.initialize()

    def connect(self):
        c = sqlite3.connect(self.path, timeout=30)
        c.row_factory = sqlite3.Row
        return c

    def initialize(self):
        with self.connect() as c:
            c.executescript('''
            CREATE TABLE IF NOT EXISTS imagery (
              item_id TEXT PRIMARY KEY, collection_id TEXT, title TEXT,
              acquired TEXT, platform TEXT, geometry_json TEXT,
              properties_json TEXT NOT NULL, item_json TEXT NOT NULL,
              saved_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS downloads (
              id INTEGER PRIMARY KEY AUTOINCREMENT, item_id TEXT,
              collection_id TEXT, output_directory TEXT, status TEXT,
              message TEXT, created_at TEXT);
            CREATE TABLE IF NOT EXISTS processing_jobs (
              job_id TEXT PRIMARY KEY, process_id TEXT, status TEXT,
              response_json TEXT, updated_at TEXT);
            ''')

    def save_item(self, item):
        props = item.get("properties") or {}
        item_id = str(item.get("id") or "")
        if not item_id:
            raise ValueError("STAC item is missing its id.")
        with self.connect() as c:
            c.execute('''INSERT INTO imagery VALUES (?,?,?,?,?,?,?,?,?)
            ON CONFLICT(item_id) DO UPDATE SET
            collection_id=excluded.collection_id, title=excluded.title,
            acquired=excluded.acquired, platform=excluded.platform,
            geometry_json=excluded.geometry_json,
            properties_json=excluded.properties_json,
            item_json=excluded.item_json''', (
                item_id, item.get("collection") or item.get("collection_id"),
                props.get("title") or props.get("productName") or item_id,
                props.get("datetime") or props.get("start_datetime"),
                props.get("platform") or props.get("constellation"),
                json.dumps(item.get("geometry")) if item.get("geometry") is not None else None,
                json.dumps(props, default=str), json.dumps(item, default=str),
                datetime.now(timezone.utc).isoformat()))

    def save_items(self, items):
        for item in items:
            self.save_item(item)
        return len(items)

    def list_imagery(self, limit=1000):
        with self.connect() as c:
            return [dict(r) for r in c.execute(
                "SELECT * FROM imagery ORDER BY saved_at DESC LIMIT ?", (int(limit),))]

    def get_item(self, item_id):
        with self.connect() as c:
            r = c.execute("SELECT * FROM imagery WHERE item_id=?", (item_id,)).fetchone()
            return dict(r) if r else None

    def log_download(self, item_id, collection, folder, status, message=""):
        with self.connect() as c:
            c.execute("INSERT INTO downloads(item_id,collection_id,output_directory,status,message,created_at) VALUES(?,?,?,?,?,?)",
                (item_id, collection, str(folder), status, message, datetime.now(timezone.utc).isoformat()))

    def list_downloads(self):
        with self.connect() as c:
            return [dict(r) for r in c.execute("SELECT * FROM downloads ORDER BY id DESC")]

    def save_job(self, job_id, process_id, status, response):
        with self.connect() as c:
            c.execute('''INSERT INTO processing_jobs VALUES(?,?,?,?,?)
            ON CONFLICT(job_id) DO UPDATE SET status=excluded.status,
            response_json=excluded.response_json, updated_at=excluded.updated_at''',
            (str(job_id), process_id, str(status), json.dumps(response, default=str),
             datetime.now(timezone.utc).isoformat()))

    def list_jobs(self):
        with self.connect() as c:
            return [dict(r) for r in c.execute("SELECT * FROM processing_jobs ORDER BY updated_at DESC")]
