import numpy as np
import api_endpoints.api_client

class Coordinate_Transformer:
    """

    Instances of this class can be initialised with either latitude/longitude or easting/northing
    coordinates. The class will then convert the coordinates to the other format.

    The class uses the OSGB36 ellipsoid and the Helmert transformation to convert between the two formats.
    * Note conversion from easting/ northing to lat/ long is done using an API call to the BGS website due to
        inaccuracies in the code (which is commented out)
    * Note conversion from lat/ long to easting/ northing is done using the Helmert transformation and is accurate

    """

    __tolerance_dict = {  # tolerance level for the conversion -> used during iteration to tell when to stop
        True: 1e-12,
        False: 1e-6
    }

    def __init__(self, latitude_longitude_list: list = None, easting_northing_list: list = None,
                 high_accuracy: bool = False) -> None:

        """

        Initialise the class with either latitude/longitude or easting/northing coordinates
        Handles conversion between the two formats automatically

        :param latitude_longitude_list: [latitude: float, longitude: float]
        :param easting_northing_list: [eastings: float, northings: float]
        :param high_accuracy: True for requires high accuracy, False for low accuracy
        """

        self.tolerance_level = self.__tolerance_dict[high_accuracy]  # set tolerance level based on high_accuracy flag

        self.latitude_longitude_list = None if latitude_longitude_list is None else latitude_longitude_list
        self.easting_northing_list = None if easting_northing_list is None else easting_northing_list


        if self.easting_northing_list is None and self.latitude_longitude_list is None:  # if no values are provided
            print('Coordinate transformer: no values supplied')
            return None

        if self.latitude_longitude_list is not None:
            if set([type(element) for element in self.latitude_longitude_list]) != {float}:
                print('Coordinate transformer: easting_northing_list is not of type float')
                return None

        # at this stage, we know that at least one of the lists is not empty
        # so we could just start with the easting_northing, and just take latitude_longitude if it is not None
        self.supplied_coordinate_list = easting_northing_list if easting_northing_list is not None else latitude_longitude_list

        if len(self.supplied_coordinate_list) != 2:  # in case more than 2 values are supplied (beyond lat/ long or easting/ northing)
            print(
                f'Coordinate transformer: length of supplied coordinate {self.supplied_coordinate_list} is not 2 ({len(self.supplied_coordinate_list)})')
            raise ValueError(f"Length of supplied coordinate {self.supplied_coordinate_list} is not 2")

        self.__fetch_missing_data()  # fetch missing data

    def __fetch_missing_data(self) -> None:

        """

        Fetch missing data based on the data provided -> automatically determine what data is missing
        and fetches corresponding data

        :return: Nothing
        """

        # if both are provided
        if self.easting_northing_list is not None and self.latitude_longitude_list is not None:
            return None  # no need to fetch missing data

        # if only easting_northing is provided
        if self.easting_northing_list is not None and self.latitude_longitude_list is None:

            self.latitude_longitude_list = list(
                self._osgb36_easting_northing_to_latlon(self.easting_northing_list[0],
                                                        self.easting_northing_list[1])
            )

        # if only latitude_longitude is provided
        elif self.latitude_longitude_list is not None and self.easting_northing_list is None:

            self.easting_northing_list = list(
                self._latlon_to_osgb36_easting_northing(self.latitude_longitude_list[0],
                                                        self.latitude_longitude_list[1])
            )

    def _helmert_transform(self, latitude, longitude, h) -> tuple[float, float, float]:

        """

        Helmert transformation to convert between WGS84 and OSGB36 ellipsoids
        Use Matrix multiplication to convert between the two ellipsoids

        :param latitude: original latitude in WGS84
        :param longitude: original longitude in WGS84
        :param h: height above ellipsoid
        :return: tuple of (latitude, longitude, height above ellipsoid in OSGB36)
        """

        # Data used here can be found on Ordnance Survey website: https://www.ordnancesurvey.co.uk/gps/transformation/
        print('Coordinate transformer: Helmert transform')
        # WGS84 ellipsoid constants
        a_wgs84 = 6378137.0  # semi-major axis (i.e., radius along equator)
        f_wgs84 = 1 / 298.257223563  # semi-minor axis (i.e., radius along poles)

        # OSGB36 ellipsoid constants
        a_osgb36 = 6377563.396
        f_osgb36 = 1 / 299.3249646

        # Helmert transformation parameters (WGS84 to OSGB36)
        t_x = -446.448
        t_y = 125.157
        t_z = -542.060
        r_x = -0.1502 / 3600 * np.pi / 180
        r_y = -0.2470 / 3600 * np.pi / 180
        r_z = -0.8421 / 3600 * np.pi / 180
        s = 20.4894 * 10 ** -6

        # Begin calculating

        latitude_radians, longitude_radians = np.radians(latitude), np.radians(
            longitude)  # Change latitude_float_in_osgb36 longitude to radian

        # Calculate prime vertical radius of curvature
        e2_wgs84 = 2 * f_wgs84 - f_wgs84 ** 2
        N = a_wgs84 / np.sqrt(1 - e2_wgs84 * np.sin(latitude_radians) ** 2)

        # Convert to Cartesian coord
        x_wgs84 = (N + h) * np.cos(latitude_radians) *np.cos(longitude_radians)
        y_wgs84 = (N + h) * np.cos(latitude_radians) * np.sin(longitude_radians)
        z_wgs84 = ((1 - e2_wgs84) * N + h) * np.sin(latitude_radians)

        # Helmert transform
        R = np.array([[1 + s, -r_z, r_y],  # rotate + scale
                      [r_z, 1 + s, -r_x],
                      [-r_y, r_x, 1 + s]])
        T = np.array([t_x, t_y, t_z])   # translate

        coordinates_in_wgs84 = np.array([x_wgs84, y_wgs84, z_wgs84])
        coordinates_in_osgb36 = T + R @ coordinates_in_wgs84

        # Convert back to geodetic OSGB36 coord
        x_osgb36, y_osgb36, z_osgb36 = coordinates_in_osgb36  # coordinates_in_osgb36 is numpy array
        e2_osgb36 = 2 * f_osgb36- f_osgb36 ** 2  # calculate eccentricity
        p = np.sqrt(x_osgb36 ** 2 + y_osgb36 ** 2)
        lat_osgb36 = np.arctan2(z_osgb36,p * (1 - e2_osgb36))
        lat_osgb36_prev = 2 * np.pi

        tolerance = self.tolerance_level  # only need interger part of easting/ northing to be correct -> so dont have to be too accurate to save time
        while np.abs(lat_osgb36 - lat_osgb36_prev) > tolerance:  # iterate to get accurate enough solution
            lat_osgb36_prev = lat_osgb36
            N = a_osgb36 / np.sqrt(1 - e2_osgb36* np.sin(lat_osgb36) ** 2)
            lat_osgb36 = np.arctan2(z_osgb36 + e2_osgb36* N* np.sin(lat_osgb36), p)

        lon_osgb36 = np.arctan2(y_osgb36, x_osgb36)
        h_osgb36 = p /np.cos(lat_osgb36)-N

        return np.degrees(lat_osgb36), np.degrees(lon_osgb36), h_osgb36

    def _latlon_to_osgb36_easting_northing(self, latitude_float_in_osgb36, longitude_float_in_osgb36) -> tuple[
        float, float]:

        """

        Handles conversion from latitude/longitude to easting/northing coordinates
        Uses helmert transformation to convert between the two formats

        :param latitude_float_in_osgb36: latitude value in osgb36 format
        :param longitude_float_in_osgb36: longitude value in osgb36 format
        :return: tuple of (easting, northing)
        """

        # OSGB36 ellipsoid and projection constants
        a = 6377563.396
        b = 6356256.909
        f0 = 0.9996012717
        lat0 = np.radians(49)
        lon0 = np.radians(-2)
        N0 = -100000
        E0 = 400000
        e2 = 1 - (b * b) / (a * a)
        n = (a - b) / (a + b)

        # Helmert transform: WGS84 to OSGB36
        lat_osgb36, lon_osgb36, _ = self._helmert_transform(latitude_float_in_osgb36, longitude_float_in_osgb36, 0)

        latitude_float_in_osgb36 = np.radians(lat_osgb36)
        longitude_float_in_osgb36 = np.radians(lon_osgb36)

        # Calculate meridional arc
        M = (b * f0 * (
                (1 + n + (5 / 4) * n ** 2 + (5 / 4) * n ** 3) * (latitude_float_in_osgb36 - lat0)
                - (3 * n + 3 * n ** 2 + (21 / 8) * n ** 3) * np.sin(latitude_float_in_osgb36 - lat0) * np.cos(
            latitude_float_in_osgb36 + lat0)
                + ((15 / 8) * n ** 2 + (15 / 8) * n ** 3) * np.sin(2 * (latitude_float_in_osgb36 - lat0)) * np.cos(
            2 * (latitude_float_in_osgb36 + lat0))
                - (35 / 24) * n ** 3 * np.sin(3 * (latitude_float_in_osgb36 - lat0)) * np.cos(
            3 * (latitude_float_in_osgb36 + lat0))
        ))

        # transverse radius curvature
        nu = a * f0 /np.sqrt(1 - e2 * np.sin(latitude_float_in_osgb36) ** 2)
        rho = a * f0 * (1 - e2) / (1 - e2* np.sin(latitude_float_in_osgb36) ** 2) ** 1.5
        eta2 = nu / rho - 1

        northing = (N0 + M + nu * np.sin(latitude_float_in_osgb36) * np.cos(latitude_float_in_osgb36) * (
                (longitude_float_in_osgb36 - lon0) ** 2) / 2
                    + nu * np.sin(latitude_float_in_osgb36) * np.cos(latitude_float_in_osgb36) ** 3 * (
                            (longitude_float_in_osgb36 - lon0) ** 4) * (
                            5 - np.tan(latitude_float_in_osgb36) ** 2 + 9 * eta2 + 4 * eta2 ** 2) / 24
                    + nu * np.sin(latitude_float_in_osgb36) * np.cos(latitude_float_in_osgb36) ** 5 * (
                            (longitude_float_in_osgb36 - lon0) ** 6) * (
                            61 - 58 * np.tan(latitude_float_in_osgb36) ** 2 + np.tan(
                        latitude_float_in_osgb36) ** 4 + 270 * eta2 - 330 * np.tan(
                        latitude_float_in_osgb36) ** 2 * eta2) / 720)

        easting = (E0 + nu * (longitude_float_in_osgb36 - lon0) * np.cos(latitude_float_in_osgb36)
                   + (nu / 6) * np.cos(latitude_float_in_osgb36) ** 3 * ((longitude_float_in_osgb36 - lon0) ** 3) * (
                           1 - np.tan(latitude_float_in_osgb36) ** 2 + eta2)
                   + (nu / 120) * np.cos(latitude_float_in_osgb36) ** 5 * ((longitude_float_in_osgb36 - lon0) ** 5) * (
                           5 - 18 * np.tan(latitude_float_in_osgb36) ** 2 + np.tan(
                       latitude_float_in_osgb36) ** 4 + 14 * eta2 - 58 * np.tan(latitude_float_in_osgb36) ** 2 * eta2))


        easting = round(easting)
        northing = round(northing)

        return easting, northing

    def _osgb36_easting_northing_to_latlon(self, easting, northing) -> tuple[float, float]:

        """

        Handles conversion from easting/northing to latitude/longitude coordinates
        * Conversion from easting/ northing to lat/ long is done using an API call to the BGS website due to inaccuracies
        """

        api_call_to_osgb36_url = 'http://webapps.bgs.ac.uk/data/webservices'
        api_call_handler = api_endpoints.api_client.APIClient(base_url=api_call_to_osgb36_url)

        response = api_call_handler.get(
            endpoint='/CoordConvert_LL_BNG.cfc?method=BNGtoLatLng&easting={}&northing={}'.format(easting, northing))
        response_json = response.json() if response is not None else None
        if response_json is None or 'LATITUDE' not in response_json or 'LONGITUDE' not in response_json:
            print('Coordinate transformer: Error with lat/ long conversion')
            return ()

        lat = response_json['LATITUDE']
        long = response_json['LONGITUDE']
        return round(lat, 6), round(long, 6)

    def get_coordinate_easting_northing(self) -> list:

        """

        Retrieve the easting and northing coordinates as a list

        :return: [eastings, northings]
        """

        return self.easting_northing_list

    def get_coordinate_latitude_longitude(self) -> list:

        """

        Retrieve the latitude and longitude coordinates as a list

        :return: array of [latitude, longitude]
        """

        return self.latitude_longitude_list

if __name__ == "__main__":

    valid_lat_long = [53.476877, -2.2298074] # expect to see [384845, 397819]
    valid_easting_northing = [384845, 397819] # expect to see [53.476877, -2.2298074]
    invalid_coord = ['invalid',  'coordinate']

    print('-'*25)
    handler = Coordinate_Transformer(latitude_longitude_list=valid_lat_long)
    print('Converting Valid Lat Long to Easting/ Northing')
    print('lat/ long:', handler.get_coordinate_latitude_longitude())
    print('-'*25)

    handler = Coordinate_Transformer(easting_northing_list=valid_easting_northing)
    print('Converting Valid Easting/ Northing to Lat Long')
    print('easting/ northing:', handler.get_coordinate_easting_northing())
    print('-'*25)

    handler = Coordinate_Transformer(latitude_longitude_list=invalid_coord)
    print('Converting Valid Coordinates')
    print('lat/ long', handler.get_coordinate_latitude_longitude())
    print('easting/ northing:', handler.get_coordinate_easting_northing())
    print('-'*25)
