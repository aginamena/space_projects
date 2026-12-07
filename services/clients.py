from functools import lru_cache
from config.settings import USERNAME, PASSWORD, ENVIRONMENT, validate_config

def aaa_client():
    validate_config()
    from eodms import aaa
    return aaa.AAA_API(USERNAME, PASSWORD)

@lru_cache(maxsize=1)
def search_client():
    from eodms import search
    return search.Search_API(aaa_api=aaa_client(), environment=ENVIRONMENT)

def dds_client():
    from eodms import dds
    return dds.DDS_API(aaa_client())

def processes_client():
    from eodms import Processes_API
    return Processes_API(aaa_api=aaa_client(), environment=ENVIRONMENT)
