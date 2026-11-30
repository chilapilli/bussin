import zipfile
from typing import Dict, Any, Optional, List

import requests


class APIClient:
    """
    API client for making HTTP GET requests.

    base_url (str): The base URL for the API.
    headers (Dict[str, str]): Optional headers to include in the request.
    """

    def __init__(self, base_url: str, headers: Optional[Dict[str, str]] = None):
        """
        Initializes APIClient with a base URL and optional headers.

        :param base_url: The base URL for the API.
        :param headers: Optional dict of headers to include in the request.
        """
        self.base_url = base_url
        self.headers = headers or {}  # Use an empty dictionary if headers is None

    def _request(self,
                 method: str,
                 endpoint: str,
                 params: Optional[Dict[str, Any]] = None,
                 stream: bool = False) -> requests.Response:
        """
        Sends an HTTP request to the API.

        :param method: The HTTP method to use ('GET').
        :param endpoint: The API endpoint to call (relative to the base URL).
        :param params: Optional query parameters for the request.
        :param stream: Whether to stream the response (useful for large files).
        :return: The raw response object.
        :raises: requests.RequestException if the request fails.
        """
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        response = requests.request(method, url, headers=self.headers, params=params, stream=stream)

        print(f"API Client: Status Code: {response.status_code}")
        if not stream:
            # pass
            print(f"API Client: Response Content Retrieved Successfully.")

        try:
            response.raise_for_status()  # Raise an error for HTTP error responses
        except requests.HTTPError as http_err:
            print(f"API Client: HTTP error occurred: {http_err}")
            raise
        except Exception as err:
            print(f"API Client: Other error occurred: {err}")
            raise

        return response

    def get(self,
            endpoint: str,
            params: Optional[Dict[str, Any]] = None,
            stream: bool = False) -> requests.Response | None:
        """
        Sends an HTTP GET request to the API.

        :param endpoint: The API endpoint to call.
        :param params: Optional query parameters for the GET request.
        :param stream: Whether to stream the response (useful for large files).
        :return: The raw response object.
        """

        try:
            response = self._request('GET', endpoint, params=params, stream=stream)
            return response

        except requests.RequestException as req_err:
            print(f"API Client: Request error occurred: {req_err}")

            return None

        except Exception as e:
            print(f'API Client: Error occurred: {e}')
            return None

    def post(self,
             endpoint: str,
             params: Optional[Dict[str, Any]] = None) -> requests.Response | None:
        """
        Sends an HTTP POST request to the API, returns None if no response receioved

        :param endpoint: The API endpoint to call.
        :param data: Optional data to include in the POST request.
        :param params: Optional query parameters for the POST request.
        :return: The raw response object.
        """
        try:
            response = requests.post(
                url=f"{self.base_url}/{endpoint.lstrip('/')}",
                headers=self.headers,
                json=params
            )
            return response

        except requests.RequestException as req_err:
            print(f"API Client: Request error occurred: {req_err}")
            return None

        except Exception as e:
            print(f'API Client: Error occurred: {e}')
            return None


    def download_file(self,
                      endpoint: str,
                      params: Optional[Dict[str, Any]] = None,
                      file_path: str = 'downloaded_file'
                      ) -> bool: # to specify status of writing
        """
        Downloads a file from the API and saves it to the specified path.

        :param endpoint: The API endpoint to call.
        :param params: Optional query parameters for the GET request.
        :param file_path: The path where the file will be saved.
        """


        response = self.get(endpoint, params=params, stream=True)

        if response is not None:
            try:
                # Write the content of the response to a file
                with open(file_path, 'wb') as file:
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            file.write(chunk)
                print(f'API Client: File downloaded successfully to {file_path}.')

            except:

                print(f"API Client: Error occurred whilst writing the file to {file_path}")
                return False

            else:

                print(f"API Client: File downloaded and saved to {file_path}")
                return True # Return True if the file was downloaded successfully

        else:
            return False

    def download_and_extract_zip(self,
                                 endpoint: str,
                                 file_path_without_zip_extension: str,
                                 params: Optional[Dict[str, Any]] = None
                                 ) \
                -> Optional[List[str]]:
        """
        Downloads a zip file from the given endpoint and extracts its contents to the specified directory.

        :param endpoint: The API endpoint to call.
        :param file_path_without_zip_extension: The directory to extract the contents of the zip file to.
        :return: List of extracted file names or None if an error occurs.
        """
        zip_path = file_path_without_zip_extension + '.zip'
        if self.download_file(endpoint, file_path=zip_path, params=params):

            try:
                with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                    zip_ref.extractall(file_path_without_zip_extension)
                    extracted_files = zip_ref.namelist()
                print(f"Files extracted to {file_path_without_zip_extension}")
                return extracted_files

            except Exception as e:
                print(f"API Client: Error occurred while extracting the zip file: {e}")
                return None

        else:
            print(f"API Client: Failed to download zip file from {endpoint}")
            return None
