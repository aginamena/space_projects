import inspect
import math
import re
from datetime import date, datetime
from services.clients import search_client
from core.database import Database


class CatalogService:
    def __init__(self, api=None, db=None):
        self.api = api or search_client()
        self.db = db or Database()

    def list_collections(self):
        """Return the catalog's available collections for selection in the UI."""
        collections = self.api.client.get_collections()
        return [
            {
                "id": collection.id,
                "title": getattr(collection, "title", None),
                "description": getattr(collection, "description", None),
            }
            for collection in collections
        ]

    def get_queryables(self, collection_id):
        collection = self.api.client.get_collection(collection_id)
        if collection is None:
            raise ValueError(f"Collection not found: {collection_id}")
        return collection.get_queryables()

    @staticmethod
    def as_dict(item):
        if isinstance(item, dict):
            return item
        if hasattr(item, "to_dict"):
            return item.to_dict()
        raise TypeError(f"Unsupported STAC item type: {type(item)!r}")

    def search(self, collection, limit=100, datetime_range=None, bbox=None, cql_filter=None):
        method = self.api.stac_search
        params = inspect.signature(method).parameters
        accepts_kwargs = any(
            parameter.kind == inspect.Parameter.VAR_KEYWORD
            for parameter in params.values()
        )
        kwargs = {"collections": [collection], "limit": int(limit)}
        optional = {"datetime": datetime_range, "bbox": bbox, "filter": cql_filter}
        missing = [
            key for key, value in optional.items()
            if value not in (None, "") and key not in params and not accepts_kwargs
        ]
        if missing:
            raise ValueError("Installed eodms-py stac_search does not support: " + ", ".join(missing))
        kwargs.update({k:v for k,v in optional.items() if v not in (None, "")})
        if cql_filter:
            kwargs["filter_lang"] = "cql2-text"
        items = list(method(**kwargs) or [])
        self.db.save_items([self.as_dict(x) for x in items])
        return items


def build_datetime_range(start_date, end_date):
    if start_date and end_date and start_date > end_date:
        raise ValueError("Start date must be on or before end date.")
    if not start_date and not end_date:
        return None

    start = f"{start_date.isoformat()}T00:00:00Z" if start_date else ".."
    end = f"{end_date.isoformat()}T23:59:59.999Z" if end_date else ".."
    return f"{start}/{end}"


def build_cql2_filter(field, operator, value=None, field_schema=None):
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_:.-]*", field or ""):
        raise ValueError("Choose a valid queryable field.")

    allowed_operators = {"=", "!=", "<", "<=", ">", ">=", "LIKE", "ILIKE", "IS NULL", "IS NOT NULL"}
    if operator not in allowed_operators:
        raise ValueError("Choose a supported filter operator.")
    if operator in {"IS NULL", "IS NOT NULL"}:
        return f"{field} {operator}"

    if value is None or value == "":
        raise ValueError("Enter a value for the selected filter.")

    schema = field_schema if isinstance(field_schema, dict) else {}
    field_type = schema.get("type")
    if isinstance(field_type, list):
        field_type = next((value for value in field_type if value != "null"), None)
    field_format = schema.get("format")
    if field_type in ("integer", "number"):
        try:
            numeric_value = int(value) if field_type == "integer" else float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Enter a valid {field_type} value.") from exc
        if isinstance(numeric_value, float) and not math.isfinite(numeric_value):
            raise ValueError("Enter a finite number.")
        rendered_value = str(numeric_value)
    elif field_type == "boolean":
        if not isinstance(value, bool):
            raise ValueError("Choose true or false.")
        rendered_value = "true" if value else "false"
    elif field_format == "date":
        try:
            parsed_date = date.fromisoformat(str(value))
        except ValueError as exc:
            raise ValueError("Enter a date in YYYY-MM-DD format.") from exc
        rendered_value = f"DATE('{parsed_date.isoformat()}')"
    elif field_format == "date-time":
        try:
            parsed_datetime = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("Enter a date-time in ISO 8601 format.") from exc
        rendered_value = f"TIMESTAMP('{parsed_datetime.isoformat()}')"
    else:
        rendered_value = "'" + str(value).replace("'", "''") + "'"

    return f"{field} {operator} {rendered_value}"
