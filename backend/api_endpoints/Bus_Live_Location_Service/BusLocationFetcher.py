from datetime import datetime, timezone

import requests

import api_endpoints.api_client
import config
from microservices.Timetable_Service import stops_info_retriever
from parser.parser import Parser
from parser.parser_by_file_types.xml_parser import get_nested_element, strip_namespaces, get_text_or_default


class BusLocationFetcher:
    def __init__(self):
        self.api_key = config.OBDS_API_KEY
        self.base_url = config.OBDS_BASE_URL
        self.location_endpoint = config.OBDS_BUS_LOCATION_ENDPOINT
        self.temp_bus_location_file_name = 'temp_bus_location.xml'
        self.default_params_dict = {'api_key': config.OBDS_API_KEY}

    def get_bus_locations(self, operator_noc: str = None, line_ref: str = None, bounding_box: str = None) -> list:
        """
        Fetches bus locations, writes response to file, parses the data, and filters expired data.

        :param operator_noc: Operator NOC code
        :param line_ref: Line reference
        :param bounding_box: Bounding box coordinates, common delimited string (minLongitude,minLatitude,maxLongitude,maxLatitude)
        :return: Filtered bus locations (where valid until time is greater than current time)
        """
        response = self._fetch_bus_location_data(operator_noc=operator_noc, line_ref=line_ref,
                                                 bounding_box=bounding_box)

        if response is None:
            print(f'BusLocationFetcher: Unable to fetch bus locations for bus {line_ref}, operator {operator_noc}')
            return []

        print(f'Response at BusLocationFetcher is: {response.status_code}')

        try:
            self._write_response_to_file(response, file_name=self.temp_bus_location_file_name)
            parsed_data = self._parse_fetched_location_data(file_name=self.temp_bus_location_file_name)
            filtered_data = self._filter_expired_data(bus_info_list=parsed_data)
            return filtered_data

        except Exception as e:
            print(f'Bus Location Fetcher: Error fetching bus locations: {e}')
            return []

    def _fetch_bus_location_data(self, operator_noc: str = None, line_ref: str = None,
                                 bounding_box: str = None) -> requests.Response:
        """
        Fetches bus location data from the OBDS API.

        :param operator_noc: Operator NOC code
        :param line_ref: Line reference
        :param bounding_box: Bounding box coordinates
        :return: API response
        """
        api_client = api_endpoints.api_client.APIClient(base_url=self.base_url)
        params = self._build_params_dict(operator_noc, line_ref, bounding_box)

        response = api_client.get(endpoint=self.location_endpoint, params=params)
        return response

    def _build_params_dict(self, operator_noc, line_ref, bounding_box) -> dict:
        """
        Builds the parameters dictionary for the API request.

        :param operator_noc: Operator NOC code
        :param line_ref: Line reference
        :param bounding_box: Bounding box coordinates
        :return: dictionary of parameters. Removes any key-value pair if the value is None
        """
        params = {
            'operatorRef': operator_noc.upper() if operator_noc else None,
            'lineRef': line_ref,
            'boundingBox': bounding_box
        }
        params.update(self.default_params_dict)
        return {key: value for key, value in params.items() if value is not None}

    def _write_response_to_file(self, response, file_name: str) -> None:
        """
        Writes API response content to a file. This is needed as Parser() class is designed to read from a file.

        :param response: API response
        :param file_name: File name to write the response content
        :return: None
        """
        try:
            with open(file_name, 'wb') as file:
                file.write(response.content)
            print(f"File written successfully to {file_name}")
        except Exception as e:
            print(f"Error writing file: {e}")

    def _parse_fetched_location_data(self, file_name):
        """
        Parses the fetched location data from the file.

        :param file_name: File name to read the data from
        :return: Parsed bus locations
        """
        handler = Parser(file_name=file_name).parser()
        root = strip_namespaces(handler.root)
        vehicle_activity_tags = root.findall('.//VehicleActivity')
        if not vehicle_activity_tags:
            print('BusLocationFetcher: No vehicle activity tags found in XML')
            return []
        return self._extract_bus_locations(vehicle_activity_tags)

    def _extract_bus_locations(self, vehicle_activity_tags):
        """
        Extracts bus location information from the XML tags

        :param vehicle_activity_tags: List of vehicle activity XML tags
        :return: List of bus locations
        """
        bus_locations = []
        for activity in vehicle_activity_tags:
            # print(f'Vehicle Activity Tag {activity} found...')
            # print('-'*30)
            bus_info = self._extract_bus_info(activity)
            if bus_info != None: bus_locations.append(bus_info) # sometimes maybe malformed
        return bus_locations

    def _extract_bus_info(self, activity):
        """
        Extracts individual bus information from the activity tag.

        :param activity: Vehicle activity XML tag
        :return: Dictionary of bus information
        """
        recorded_at_time = get_text_or_default(activity, 'RecordedAtTime')
        journey_details = get_nested_element(activity, 'MonitoredVehicleJourney')
        published_line_name = get_text_or_default(journey_details, 'PublishedLineName')
        operator_ref = get_text_or_default(journey_details, 'OperatorRef')
        origin_ref = get_text_or_default(journey_details, 'OriginRef')
        destination_ref = get_text_or_default(journey_details, 'DestinationRef')
        direction_ref = get_text_or_default(journey_details, 'DirectionRef')
        location_details = get_nested_element(journey_details, 'VehicleLocation')
        latitude = float(get_text_or_default(location_details, 'Latitude', default='0'))
        longitude = float(get_text_or_default(location_details, 'Longitude', default='0'))
        vehicle_unique_id = get_text_or_default(activity, 'Extensions', 'VehicleJourney', 'VehicleUniqueId')
        # print('Extracted Bus Info for service with vehicle_unique_id:', vehicle_unique_id)
        # print('-'*30)

        try:
            if not vehicle_unique_id:
                vehicle_unique_id = get_text_or_default(journey_details, 'VehicleRef')
            return {
                'recorded_at_time': recorded_at_time,
                'direction_ref': direction_ref,
                'published_line_name': published_line_name,
                'operator_ref': operator_ref,
                'vehicle_unique_id': vehicle_unique_id,
                'latitude': latitude,
                'longitude': longitude,
                'origin_ref': origin_ref,
                'origin_name': stops_info_retriever.StopsInfoRetriever().get_stop_name_by_atco_code(atco_code=origin_ref),
                'destination_ref': destination_ref,
                'destination_name': stops_info_retriever.StopsInfoRetriever().get_stop_name_by_atco_code(
                    atco_code=destination_ref)  # this queries the local database and handles updates automatically
            }
        except Exception:
            return None

    def _filter_expired_data(self, bus_info_list):
        """
        Filters out expired bus information based on the recorded at time
        Throws out records that are more than 15 mins old

        :param bus_info_list: List of bus information dictionaries
        :return: Filtered list of valid bus information
        """
        valid_bus_info_list = []
        for bus_info in bus_info_list:

            recorded_at_time = datetime.strptime(bus_info['recorded_at_time'], '%Y-%m-%dT%H:%M:%S%z').astimezone(timezone.utc)
            time_difference_mins = round((datetime.now(timezone.utc) - recorded_at_time).total_seconds() / 60)

            if time_difference_mins <= 15:
                valid_bus_info_list.append(bus_info | {'recorded_minutes_ago': time_difference_mins})

        return valid_bus_info_list


if __name__ == '__main__':
    handler = BusLocationFetcher()

    # test code for normal data
    print('-'*30)
    print('Getting Bus Location from line_ref, operator_noc')
    result = handler.get_bus_locations(line_ref='84', operator_noc='SULV')
    print(result)

    # test code for normal data
    print('-'*30)
    print('Getting Bus Location from coordinate bounding_box')
    result = handler.get_bus_locations(bounding_box='-2.93,53.374,-3.085,53.453')
    print(result)

    # test data for erroneous data
    print('-' * 30)
    print('Getting Bus Location from line_ref, operator_noc')
    result = handler.get_bus_locations(line_ref=None, operator_noc=None)
    print(result)
