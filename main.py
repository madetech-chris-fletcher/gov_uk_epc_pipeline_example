import httpx
import os
import duckdb
from enum import StrEnum
import logging

logger = logging.getLogger(__name__)
logger.setLevel(logging.DEBUG)

BASE_URL = "https://api.get-energy-performance-data.communities.gov.uk"


class Endpoint(StrEnum):
    SEARCH_EPC_DOMESTIC_JSON = "/api/domestic/search"
    BULK_EPC_DOMESTIC_JSON = "/api/files/domestic/json"


def request_file_download_url(endpoint_uri: str):
    """
    Calls the given endpoint to retrieve a full download of the ECP certificates as compressed json.
    This is specifically used for the BULK endpoint; not necessary if using the search api endpoint.
    """
    url = f"https://api.get-energy-performance-data.communities.gov.uk{endpoint_uri}"

    logger.debug("Calling url: ", url)
    bearer_token = os.getenv("API_BEARER_TOKEN")

    response = httpx.get(
        url=url,
        headers={
            "Authorization": f"Bearer {bearer_token}",
            "Accept": "application/json",
        },
    )

    logger.debug("Got: ", response.headers, response.text)

    if response.status_code == 302:
        return response.headers.get("location")


def get_db_instance() -> duckdb.DuckDBPyConnection:
    """
    Returns an in-memory duckdb instance with a precreated secret
    for the bearer token that will be used for all endpoints under the
    base url for the API.
    """
    conn = duckdb.connect()
    conn.sql(f"""
        create temporary secret http_auth (
            type http,
            bearer_token '{os.getenv("API_BEARER_TOKEN")}',
            scope '{BASE_URL}'
        )
    """)

    return conn


def main():
    endpoint_uri = Endpoint.SEARCH_EPC_DOMESTIC_JSON
    search_parameter = "?council[]=Manchester"
    search_url = f"{BASE_URL}{endpoint_uri}{search_parameter}"

    conn = get_db_instance()

    # create initial table to collect data and check result size
    _initial_response = conn.read_json(search_url).to_table("initial_response")

    pagination_data = conn.sql("select pagination from initial_response").fetchone()[0]
    total_records = pagination_data.get("totalRecords")
    total_pages = pagination_data.get("totalPages")
    page_size = pagination_data.get("pageSize")
    current_page = pagination_data.get("currentPage")
    next_page = pagination_data.get("nextPage")

    pagination_urls = [
        f"{search_url}&page={page_number}"
        for page_number in range(next_page, total_pages + 1)
    ]

    print(pagination_urls)


if __name__ == "__main__":
    main()
