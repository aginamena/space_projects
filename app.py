import streamlit as st
from dashboard import views

st.set_page_config(page_title="Earth Observation Data Platform",page_icon="🛰️",layout="wide")
st.sidebar.title("🛰️ EO Data Platform")
page=st.sidebar.radio("Modules",["Overview","Satellite search","Downloads","Processing","Metadata archive","Footprint map"])
st.sidebar.caption("EODMS learning capstone")
routes={"Overview":views.overview,"Satellite search":views.search_page,"Downloads":views.downloads_page,
        "Processing":views.processing_page,"Metadata archive":views.metadata_page,"Footprint map":views.map_page}
routes[page]()
