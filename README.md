# Earth Observation Data Platform

A Streamlit learning capstone using the official `eodms-py` package.

## Install

Python 3.10+ is recommended.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install git+https://github.com/eodms-sgdot/eodms-py.git
pip install -r requirements.txt
# Copy .env.example to .env and add your EODMS credentials
streamlit run app.py
```

## Modules

- STAC catalog search and local SQLite metadata archive
- Search across live EODMS collections, with optional date, place/address, and guided CQL2 filters
- DDS imagery download interface
- OGC Processes discovery, schema inspection, job polling and result downloads
- Footprint map
- CSV and GeoJSON exports
- Download and processing-job history

## Notes

This project uses documented EODMS client entry points: `aaa.AAA_API`,
`search.Search_API`, `dds.DDS_API`, and `Processes_API`. EODMS collection
availability, filters, item access, and process inputs depend on the live
service and your account. The app inspects the installed `stac_search`
signature before passing optional filters. It does not guess arbitrary
processing inputs: inspect the live process schema before submitting jobs.

The DDS flow requires a real item UUID and collection. Downloads may be large.
Keep `.env` private and never commit credentials.

The search page loads available collection fields from the EODMS catalog. Dates
can be supplied independently or left blank. Place names and addresses are
resolved with OpenStreetMap's Nominatim service to create the search boundary.
CQL2 filters are built from the selected collection's queryable fields and
their advertised types/allowed values.

The footprint map uses Esri World Imagery tiles rather than OpenStreetMap's
volunteer-run tile servers.

Run offline tests with `pytest -q`.
