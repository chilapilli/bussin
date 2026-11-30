# Contains utility functions for type checking and validation
from api_endpoints import api_client

def _is_internet_available() -> bool:
    """
    Checks if the internet is available by making a simple HTTP request.
    :return: bool - True if internet is available, otherwise False.
    """

    print(f'Utils/ Checking for internet connection...')

    try:
        response = api_client.APIClient(base_url='https://www.google.com').get(endpoint='')

        if int(response.status_code) == 200:
            return True
        else:
            return False

    except Exception as e:
        print(f'Utils: Exception occured whilst attempting for internet connection ({e})')
        return False
