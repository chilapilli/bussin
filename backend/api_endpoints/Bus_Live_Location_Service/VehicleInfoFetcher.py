import requests, config
import api_endpoints.api_client

class VehicleInfoFetcher:
    """
    A class to fetch vehicle information from the DVLA API.
    Common uses: fetching vehicle make, model, colour etc. from the registration number
    """
    @staticmethod
    def fetch_vehicle_info(vehicle_registration: str, extract_attributes: list) -> dict:
        """
        Fetches vehicle information from the DVLA API.

        :param vehicle_registration: vehicle registration number
        :extract_attributes: list of attributes to extract from the response

        :return: dictionary containing the extracted attributes, values would be None if not found
        """
        headers = {
            'x-api-key': config.DVLA_API_KEY,
            'Content-Type': 'application/json'
        }

        handler = api_endpoints.api_client.APIClient(base_url=config.DVLA_API_BASE_URL, headers=headers)
        response = handler.post(endpoint=config.DVA_API_ENDPOINT, params={'registrationNumber': vehicle_registration})

        vehicle_info_dict = VehicleInfoFetcher._parse_dvla_response(response=response, extract_attributes=extract_attributes)
        return vehicle_info_dict

    @staticmethod
    def _parse_dvla_response(response: requests.Response, extract_attributes: list) -> dict:
        """
        Parses the DVLA API response and extracts specified attributes.

        Accepted attributes (case sensitive): 'registrationNumber', 'make', 'model', 'colour', 'yearOfManufacture', 'fuelType', 'engineCapacity', 'motStatus', 'motExpiryDate'


        :param response: requests.Response object from the DVLA API
        :param extract_attributes: list of attribute names to extract from the response, must match the keys in DVLA API response
        """
        extracted_info = {attribute: None for attribute in extract_attributes}

        if response is None or response.status_code != 200:
            print('VehicleInfoFetcher: Error obtaining vehicle information from DVLA API')
            return extracted_info


        try:
            response_json = response.json()
            for attribute in extract_attributes:
                extracted_info[attribute] = str(response_json.get(attribute, None))

        except Exception:
            print('VehicleInfoFetcher: Error parsing DVLA API response')
        return extracted_info


# Test code
if __name__ == "__main__":

    # test code for normal data
    vehicle_info = (VehicleInfoFetcher.
                    fetch_vehicle_info(
        vehicle_registration='LK11UPW',
        extract_attributes=['make', 'colour']))
    print(vehicle_info)

    """---------------"""

    # test code for erroneous data
    vehicle_info = (VehicleInfoFetcher.
                    fetch_vehicle_info(
        vehicle_registration='invalid',
        extract_attributes=['make', 'colour']))
    print(vehicle_info)
