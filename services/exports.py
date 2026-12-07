import json
import pandas as pd
from core.database import Database

def csv_bytes():
    return pd.DataFrame(Database().list_imagery(100000)).to_csv(index=False).encode("utf-8")

def geojson_bytes():
    features = []
    for row in Database().list_imagery(100000):
        if not row.get("geometry_json"):
            continue
        features.append({"type":"Feature", "geometry":json.loads(row["geometry_json"]),
            "properties":{"item_id":row["item_id"], "collection_id":row["collection_id"],
            "title":row["title"], "acquired":row["acquired"], "platform":row["platform"]}})
    return json.dumps({"type":"FeatureCollection","features":features}, indent=2).encode("utf-8")
