import json
import api_endpoints.api_client
import config
import determination.Location_Service.Coordinate_Transformer

class Location_Transformer:
    """
    Handle conversion between latitude/longitude, postcode, and easting/northing.

    Initialized with ANY postcode or latitude/longitude (as a list) or easting/northing (as a list).
    Can still be initialized with only 2 or 3 of the above, but will fetch missing data based on precedence:
        1. Latitude/Longitude
        2. Postcode
        3. Easting/Northing

    Raises exception if no data provided.
    """

    def __init__(self, postcode: str = None, latitude_longitude_list: list = None, easting_northing_list: list = None) -> None:
        """
        Initialize the Location_Transformer with provided data and fetch missing data based on precedence.

        :param postcode: Postcode as a string.
        :param latitude_longitude_list: [latitude, longitude] as a list.
        :param easting_northing_list: [easting, northing] as a list.
        """
        self._initialize_attributes(postcode, latitude_longitude_list, easting_northing_list)
        self._fetch_missing_data()

    def _initialize_attributes(self, postcode, latitude_longitude_list, easting_northing_list):
        """Initialize attributes with provided data or set to None if not provided."""
        self.easting_northing_array = easting_northing_list
        self.latitude_longitude_array = latitude_longitude_list
        self.postcode = postcode.upper() if postcode else None

        self.latitude = latitude_longitude_list[0] if latitude_longitude_list else None
        self.longitude = latitude_longitude_list[1] if latitude_longitude_list else None

        self.easting = easting_northing_list[0] if easting_northing_list else None
        self.northing = easting_northing_list[1] if easting_northing_list else None

        if not any([self.postcode, self.latitude_longitude_array, self.easting_northing_array]):
            raise ValueError('No data provided for Location_Transformer')

    def _fetch_missing_data(self):
        """Fetch missing data based on precedence: lat/long -> postcode -> easting/northing."""
        if not self.latitude_longitude_array:
            self.latitude_longitude_array = self._fetch_lat_long()
            if self.latitude_longitude_array:
                self.latitude, self.longitude = self.latitude_longitude_array

        if not self.easting_northing_array:
            self.easting_northing_array = self._fetch_easting_northing()
            if self.easting_northing_array:
                self.easting, self.northing = self.easting_northing_array

        if not self.postcode:
            self.postcode = self._fetch_postcode()

    def _fetch_lat_long(self):
        """Fetch latitude and longitude based on provided postcode or easting/northing."""
        lat_long = self._fetch_lat_long_from_postcode()
        if not lat_long:
            lat_long = self._fetch_lat_long_from_easting_northing()
        return lat_long

    def _fetch_lat_long_from_easting_northing(self):
        """Fetch latitude and longitude based on provided easting and northing."""
        if self.easting_northing_array:
            transformer = determination.Location_Service.Coordinate_Transformer.Coordinate_Transformer(
                easting_northing_list=self.easting_northing_array)
            return transformer.get_coordinate_latitude_longitude()
        return None

    def _fetch_lat_long_from_postcode(self):
        """Fetch latitude and longitude based on provided postcode."""
        if self.postcode:
            fetcher = api_endpoints.api_client.APIClient(base_url=config.POSTCODE_API_BASE_URL)
            endpoint = f'{config.POSTCODE_API_POSTCODE_TO_LAT_LONG_ENDPOINT}/{self.postcode}'
            response = fetcher.get(endpoint=endpoint)
            try:
                if response.status_code == 200:
                    data = json.loads(response.text)
                    return [data['result']['latitude'], data['result']['longitude']]
                else:
                    print(f'Error with postcode server, bad response: {response.status_code}')
            except (AttributeError, KeyError):
                print(f'Error with provided postcode: {self.postcode}')
        return None

    def _fetch_postcode(self):
        """Fetch postcode based on the provided latitude and longitude."""
        if self.latitude is not None and self.longitude is not None:
            fetcher = api_endpoints.api_client.APIClient(base_url=config.POSTCODE_API_BASE_URL)
            endpoint = f'{config.POSTCODE_API_LAT_LONG_TO_POSTCODE_ENDPOINT}lon={self.longitude}&lat={self.latitude}'
            response = fetcher.get(endpoint=endpoint)
            if response == None or response.status_code == 404:
                print('Error with postcode services, bad response: 404')
                return []
            if response.status_code == 200:
                data = json.loads(response.text)
                if data['result']:
                    return data['result'][0]['postcode']
                else:
                    return []
            else:
                print(f'Error with postcode server, bad response: {response.status_code}')
        return []

    def _fetch_easting_northing(self):
        """Fetch easting and northing based on the provided latitude and longitude."""
        if self.latitude is not None and self.longitude is not None:
            transformer = determination.Location_Service.Coordinate_Transformer.Coordinate_Transformer(
                latitude_longitude_list=[self.latitude, self.longitude])
            return transformer.get_coordinate_easting_northing()
        return None

if __name__ == '__main__':

    print('-'*30)
    print('Initialising from a postcode')
    handler = Location_Transformer(postcode='AL11UJ')
    print(handler.latitude_longitude_array)
    print(handler.easting_northing_array)
    print(handler.postcode)

    print('-'*30)
    print('Initialising from a lat/ long')
    handler = Location_Transformer(latitude_longitude_list=
                                   [51.7354,-0.31346])
    print(handler.latitude_longitude_array)
    print(handler.easting_northing_array)
    print(handler.postcode)

    print('-'*30)
    print('Initialising from a easting/ northing')
    handler = Location_Transformer(easting_northing_list=
                                   [384000, 400000])
    print(handler.latitude_longitude_array)
    print(handler.easting_northing_array)
    print(handler.postcode)
