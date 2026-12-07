import json
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st
import folium
from streamlit_folium import st_folium
from core.database import Database
from config.settings import DEFAULT_COLLECTION, DOWNLOAD_DIRECTORY
from services.catalog import CatalogService, build_cql2_filter, build_datetime_range
from services.downloader import DownloadService
from services.processing import ProcessingService
from services.exports import csv_bytes, geojson_bytes
from services.geocoding import resolve_location_bbox


@st.cache_data(ttl=300)
def _available_collections():
    return CatalogService().list_collections()


@st.cache_data(ttl=300)
def _collection_queryables(collection_id):
    return CatalogService().get_queryables(collection_id)


def _filter_operators(field_schema):
    schema = field_schema if isinstance(field_schema, dict) else {}
    field_type = schema.get("type")
    if isinstance(field_type, list):
        field_type = next((value for value in field_type if value != "null"), None)
    operators = ["=", "!=", "IS NULL", "IS NOT NULL"]
    if field_type in {"integer", "number"}:
        operators[2:2] = ["<", "<=", ">", ">="]
    elif schema.get("format") in {"date", "date-time"}:
        operators[2:2] = ["<", "<=", ">", ">="]
    elif field_type == "string" and not schema.get("enum"):
        operators[2:2] = ["LIKE", "ILIKE"]
    return operators


def _cql_filter_controls(queryables):
    properties = queryables.get("properties", {}) if isinstance(queryables, dict) else {}
    field_names = sorted(properties)
    selected_field = st.selectbox("Filter field", ["No filter", *field_names])
    if selected_field == "No filter":
        return None, False

    field_schema = properties[selected_field]
    field_schema = field_schema if isinstance(field_schema, dict) else {}
    description = field_schema.get("description")
    if description:
        st.caption(description)
    value_type = field_schema.get("type", "string")
    if isinstance(value_type, list):
        value_type = next((value for value in value_type if value != "null"), "string")
    if field_schema.get("enum"):
        st.caption("Allowed values: " + ", ".join(str(value) for value in field_schema["enum"]))

    operator = st.selectbox(
        "Match condition",
        _filter_operators(field_schema),
        format_func=lambda value: {
            "=": "is equal to (=)",
            "!=": "is not equal to (!=)",
            "<": "is less than (<)",
            "<=": "is less than or equal to (<=)",
            ">": "is greater than (>)",
            ">=": "is greater than or equal to (>=)",
            "LIKE": "matches pattern (LIKE)",
            "ILIKE": "matches pattern, ignoring case (ILIKE)",
            "IS NULL": "has no value (IS NULL)",
            "IS NOT NULL": "has a value (IS NOT NULL)",
        }[value],
    )
    if operator in {"IS NULL", "IS NOT NULL"}:
        value = None
    elif field_schema.get("enum"):
        value = st.selectbox("Value", field_schema["enum"], format_func=str)
    elif value_type == "boolean":
        value = st.selectbox("Value", [True, False], format_func=lambda item: str(item).lower())
    elif value_type in {"integer", "number"}:
        value = st.text_input("Value", placeholder="For example: 10")
    elif field_schema.get("format") == "date":
        value = st.date_input("Value", value=None)
        value = value.isoformat() if value else None
    elif field_schema.get("format") == "date-time":
        value = st.text_input("Value", placeholder="2025-01-01T12:00:00Z")
    else:
        value = st.text_input("Value", placeholder="Enter a value for this field")

    if value is None or value == "":
        st.caption("Choose or enter a value to build the CQL2 filter.")
        return None, True
    try:
        expression = build_cql2_filter(selected_field, operator, value, field_schema)
    except ValueError as exc:
        st.warning(str(exc))
        return None, True
    st.caption("CQL2 filter sent to the catalog:")
    st.code(expression, language="sql")
    return expression, True

def overview():
    st.title("Earth Observation Data Platform")
    db=Database(); records=db.list_imagery(); downloads=db.list_downloads(); jobs=db.list_jobs()
    a,b,c=st.columns(3)
    a.metric("Saved imagery",len(records)); b.metric("Download attempts",len(downloads)); c.metric("Processing jobs",len(jobs))
    if records:
        df=pd.DataFrame(records)
        counts=df["collection_id"].fillna("Unknown").value_counts().rename_axis("Collection").reset_index(name="Records")
        st.plotly_chart(px.bar(counts,x="Collection",y="Records"),use_container_width=True)
        st.dataframe(df[["item_id","collection_id","title","acquired","platform"]],use_container_width=True)
    else:
        st.info("Start with Satellite search to discover EODMS imagery.")

def search_page():
    st.title("Satellite imagery search")
    if st.button("Refresh collections"):
        _available_collections.clear()
        _collection_queryables.clear()
    try:
        collections = _available_collections()
    except Exception as exc:
        st.error(f"Could not load EODMS collections: {exc}")
        return
    if not collections:
        st.warning("The EODMS catalog did not return any collections.")
        return

    collection_ids = [collection["id"] for collection in collections]
    default_index = collection_ids.index(DEFAULT_COLLECTION) if DEFAULT_COLLECTION in collection_ids else 0
    collection_id = st.selectbox(
        "Collection",
        collections,
        index=default_index,
        format_func=lambda collection: (
            f"{collection['id']} — {collection['title']}"
            if collection.get("title") else collection["id"]
        ),
    )
    collection = collection_id["id"]
    limit = st.number_input("Maximum results", 1, 1000, 100)

    st.subheader("Date interval (optional)")
    date_start, date_end = st.columns(2)
    with date_start:
        start_date = st.date_input("Start date", value=None)
    with date_end:
        end_date = st.date_input("End date", value=None)

    location = st.text_input(
        "Location (optional)",
        placeholder="City, province, country, or street address",
        help="The location name is resolved to a boundary for the catalog search.",
    )

    st.subheader("CQL2 filter (optional)")
    st.caption("Choose a field from this collection's queryables, then choose a condition and value.")
    try:
        queryables = _collection_queryables(collection)
    except Exception as exc:
        st.error(f"Could not load queryable fields for {collection}: {exc}")
        queryables = {}
    cql, cql_requested = _cql_filter_controls(queryables)
    go = st.button("Search EODMS", type="primary")
    if go:
        try:
            if cql_requested and not cql:
                raise ValueError("Complete the CQL2 filter or choose 'No filter' before searching.")
            datetime_range = build_datetime_range(start_date, end_date)
            bbox = None
            if location.strip():
                with st.spinner("Resolving location..."):
                    resolved = resolve_location_bbox(location)
                bbox = resolved["bbox"]
                st.caption(f"Searching within: {resolved['display_name']}")
            with st.spinner("Querying EODMS catalog..."):
                items = CatalogService().search(
                    collection, int(limit), datetime_range, bbox, cql
                )
            st.session_state["search_results"]=[CatalogService.as_dict(i) for i in items]
            st.success(f"Found and saved {len(items)} item(s).")
        except Exception as exc:
            st.error(f"Search failed: {exc}")
    results=st.session_state.get("search_results",[])
    if results:
        rows=[]
        for item in results:
            p=item.get("properties") or {}
            rows.append({"ID":item.get("id"),"Collection":item.get("collection"),
                "Title":p.get("title") or p.get("productName"),"Acquired":p.get("datetime"),
                "Platform":p.get("platform")})
        st.dataframe(pd.DataFrame(rows),use_container_width=True)
    else:
        st.caption("No current-session results. Previously saved records remain in the Metadata archive.")

def downloads_page():
    st.title("Imagery downloads")
    records=Database().list_imagery()
    if not records:
        st.info("Search the catalog first."); return
    choices={f"{r['item_id']} — {r.get('title') or 'Untitled'}":r for r in records}
    chosen=st.selectbox("Saved imagery item",list(choices))
    item=choices[chosen]
    folder=st.text_input("Download directory",str(DOWNLOAD_DIRECTORY))
    st.warning("Imagery can be large. Ensure you have disk space and permission to access the selected product.")
    if st.button("Download selected imagery",type="primary"):
        try:
            with st.spinner("Retrieving item through EODMS DDS..."):
                info=DownloadService().download(item["collection_id"],item["item_id"],folder)
            st.success("DDS download call completed. Verify the files in the output directory.")
            if isinstance(info,(dict,list)): st.json(info)
            else: st.write(str(info))
        except Exception as e: st.error(f"Download failed: {e}")
    history=Database().list_downloads()
    if history:
        st.subheader("Download history"); st.dataframe(pd.DataFrame(history),use_container_width=True)

def processing_page():
    st.title("OGC processing")
    st.warning("Process inputs differ. Inspect the live schema before preparing a submission. This starter app deliberately does not guess processing payloads.")
    if st.button("List available EODMS processes"):
        try: st.write(ProcessingService().list_processes())
        except Exception as e: st.error(f"Could not list processes: {e}")
    process_id=st.text_input("Process ID to inspect")
    if st.button("Print input schema"):
        if not process_id.strip(): st.warning("Enter a process ID.")
        else:
            try:
                ProcessingService().inspect_inputs(process_id.strip())
                st.success("Schema printed by the EODMS client; check the terminal output.")
            except Exception as e: st.error(str(e))
    st.divider(); st.subheader("Monitor an existing job")
    job=st.text_input("Existing job ID")
    interval=st.number_input("Polling interval (seconds)",5,300,30)
    timeout=st.number_input("Timeout (seconds)",30,7200,600)
    if st.button("Poll job"):
        try: st.write(ProcessingService().poll(job.strip(),int(interval),int(timeout)))
        except Exception as e: st.error(str(e))
    out=st.text_input("Processing output folder",str(Path(DOWNLOAD_DIRECTORY)/"processing"))
    if st.button("Download processing results"):
        try: st.write(ProcessingService().download_results(job.strip(),out))
        except Exception as e: st.error(str(e))
    if Database().list_jobs():
        st.subheader("Tracked jobs"); st.dataframe(pd.DataFrame(Database().list_jobs()),use_container_width=True)

def metadata_page():
    st.title("Metadata archive")
    rows=Database().list_imagery(100000)
    if not rows: st.info("No metadata saved yet."); return
    df=pd.DataFrame(rows)
    st.dataframe(df[["item_id","collection_id","title","acquired","platform","saved_at"]],use_container_width=True)
    item_id=st.selectbox("Inspect STAC item",df["item_id"].tolist())
    row=Database().get_item(item_id)
    if row: st.json(json.loads(row["item_json"]))
    c1,c2=st.columns(2)
    c1.download_button("Export CSV",csv_bytes(),"imagery_metadata.csv","text/csv")
    c2.download_button("Export GeoJSON footprints",geojson_bytes(),"imagery_footprints.geojson","application/geo+json")

def map_page():
    st.title("Imagery footprint map")
    features=[]
    for r in Database().list_imagery(5000):
        if r.get("geometry_json"):
            try:
                features.append({"type":"Feature","geometry":json.loads(r["geometry_json"]),
                    "properties":{"item_id":r["item_id"],"title":r["title"]}})
            except (ValueError,TypeError): pass
    if not features: st.info("No saved item geometries to display."); return
    m=folium.Map(
        location=[56,-96],
        zoom_start=3,
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Tiles © Esri — Source: Esri, Maxar, Earthstar Geographics, and the GIS User Community",
    )
    folium.GeoJson({"type":"FeatureCollection","features":features},name="EODMS items",
        tooltip=folium.GeoJsonTooltip(fields=["item_id","title"])).add_to(m)
    folium.LayerControl().add_to(m)
    st_folium(m,use_container_width=True,height=650)
