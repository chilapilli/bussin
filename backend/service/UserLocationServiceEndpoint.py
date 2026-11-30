import api_endpoints.Location_Service.Location_Transformer
import api_endpoints.Location_Service.locality
import api_endpoints.Location_Service.regionality
import microservices.Location_Service.getLocality

class UserLocationServiceEndpoint:

    def __init__(self, postcode: str = None, latitude_longitude: list = None, easting_northing: list = None) -> None:
        """
        Populates postcode/ easting_northing/ latitude_longitude upon initialization

        :param postcode: Postcode string
        :param latitude_longitude: List containing latitude and longitude
        :param easting_northing: List containing easting and northing
        """
        self.latitude_longitude = latitude_longitude
        self.easting_northing = easting_northing
        self.postcode = postcode
        self._gather_location_coordinates()

    def _gather_location_coordinates(self) -> None:
        """
        Gather location coordinates based on the provided attributes.

        :return: None
        """
        print(f"Location Requested - Postcode: {self.postcode}, Lat/ Long: {self.latitude_longitude or'Not Supplied'}, Easting/ Northing {self.easting_northing or'Not supplied'}")
        location_transformer = api_endpoints.Location_Service.Location_Transformer.Location_Transformer(
            postcode=self.postcode,
            latitude_longitude_list=self.latitude_longitude,
            easting_northing_list=self.easting_northing if self.easting_northing is not None else None
        )

        self.latitude_longitude = location_transformer.latitude_longitude_array or self.latitude_longitude or []
        self.easting_northing = location_transformer.easting_northing_array or self.easting_northing or []
        self.postcode = location_transformer.postcode or self.postcode or None

        # Ensure easting_northing has at least two elements
        if len(self.easting_northing) < 2:
            self.easting_northing = None

    def retrieve_location_info(self) -> dict:
        """
        Makes database queries to get all stored info around a particular coord

        :return: Dictionary of local information
        """
        if self.easting_northing is None:
            return self.__handle_missing_info(remarks="Invalid UK postcode supplied.")

        locality_info = self._get_locality_info()
        if not locality_info:
            return self.__handle_missing_info(remarks="No locality found for the supplied location.")
        regionality_info = self._get_regionality_info(locality_info['AdminCode'])

        local_info = self.__merge_info(locality_info, regionality_info)
        return self.__finalize_info(local_info)

    def __handle_missing_info(self, remarks: str) -> dict:
        """
        Handle the case when easting_northing is None.

        :return: Dictionary with error message
        """
        return {
            'NptgLocalityCode': None, 'LocalityName': None, 'QualiferName': None,
            'Easting': None, 'Northing': None, 'AdministrativeAreaCode': None, 'AtcoAreaCode': None,
            'ShortName': None, 'Name': None, 'latitude': None, 'longitude': None,
            'postcode': None, 'remarks': remarks
        }

    def _get_locality_info(self) -> dict:
        """
        Get locality information based on easting and northing.

        :return: Dictionary of locality information
        """
        locality_service = microservices.Location_Service.getLocality.getLocality()
        return locality_service.find_nearest_locality(
            point_to_find_nearest_coordinate_from=(self.easting_northing[0], self.easting_northing[1])
        )

    def _get_regionality_info(self, admin_code: str) -> dict:
        """
        Get regionality information based on admin code.

        :param admin_code: Administrative code
        :return: Dictionary of regionality information
        """
        regionality_handler = api_endpoints.Location_Service.regionality.Regionality()
        return regionality_handler.get_record_by_adminCode(adminCode=admin_code)[0]

    def __merge_info(self, locality_info: dict, regionality_info: dict) -> dict:
        """
        Merge locality and regionality information.

        :param locality_info: Dictionary of locality information
        :param regionality_info: Dictionary of regionality information
        :return: Merged dictionary of local information
        """
        return locality_info | regionality_info | {
            'latitude': self.latitude_longitude[0],
            'longitude': self.latitude_longitude[1],
            'postcode': self.postcode.upper() if self.postcode else None,
            'remarks': None
        }

    def __finalize_info(self, local_info: dict) -> dict:
        """
        Finalize the local information by handling missing postcode.

        :param local_info: Dictionary of local information
        :return: Finalized dictionary of local information
        """
        del local_info['AdminCode'] # this is duplicated
        if local_info['postcode'] is None:
            return self.__handle_missing_info(remarks='No valid UK postcode found for the provided coordinates. The supplied coordinate might be outside the United Kingdom.')
        return local_info

if __name__ == '__main__':
    # test code for fetching location info based on easting_northing
    handler = UserLocationServiceEndpoint(latitude_longitude=[51.752, 1.2577])
    local_info = handler.retrieve_location_info()
    print(local_info)

    # test code for fetching location info based on postcode
    handler = UserLocationServiceEndpoint(postcode='AL11UJ')
    local_info = handler.retrieve_location_info()
    print(local_info)
