import os, config, shutil
from api_endpoints.Timetable_Service.TimetableServices import TimetableServices
from microservices.Timetable_Service import timetable_parser, stop_locator_and_timetable_sorter
from datetime import datetime
from typing import Tuple, Dict, List, AnyStr


class TimetableServiceEndPoint:
    """
    1. take in atco code -> return list of all routes
    2. take in atco code and route name -> return all corressponding timetables
    """

    def get_routes_from_atco_code(self, atco_code: str) -> Dict[str, Tuple[str, str]]:
        """

        Finds all routes that operates within/ through for a given atco code.

        :param atco_code: identifier for local area, can be retrieved with postcode from Services/UserLocationService.py
        :return: dictionary of all routes that are available for a given atco code, e.g., {'134':['Redline Buses', 'RLNE'], ...}
        """
        route_dict = {}
        atco_code = self._validate_atco_code(atco_code=atco_code)

        if atco_code == -1: return route_dict  # happens when the given atco code is invalid

        datasets_info = TimetableServices().retrieve_datasets_info_by_noc_and_operator(atco_code=atco_code)

        for dataset in datasets_info:

            operator_name = dataset['operatorName']
            operator_noc = dataset['noc'][0]  # picking any would work as long as they are in the same list of noc
            for line in dataset['lines']:
                route_dict[line] = (operator_name, operator_noc)

        return self._sort_dict(route_dict)

    def get_timetable_by_atco_route_noc(self, atco_code: str,
                                        route_number: str,
                                        noc: str,
                                        date_to_search_from_ISO8601: str,
                                        coordinate_to_search_from: Tuple[float, float]) \
            -> Dict[str, AnyStr]:
        """

        Returns the timetable valid at the given date and time for the given atco code, route number, and NOC.
        For exception handling, the function returns a dictionary with a 'remarks' key if any error occurs.

        :param atco_code: identifier for the local area, can be retrieved with postcode from Services/UserLocationService.py
        :param route_number: name of the bus route
        :param noc: identifier for the bus operator
        :param date_to_search_from_ISO8601: the date and time at which the timetable is to be searched, in format 'YYYY-MM-DDTHH:MM:SS+00:00' (ISO8601)
        :param coordinate_to_search_from: tuple of (latitude, longitude) from where the closest stops are to be found
        :return: dictionary containing the closest stops, timetables, stop points, and remarks if any error occurs
        """

        output_dict = self._initialize_output_dict()

        # Check the atco code
        atco_code = self._validate_atco_code(atco_code=atco_code)
        if atco_code == -1:  # happens when the given atco code is invalid
            output_dict['remarks'] = 'Invalid ATCO code.'
            self._cleanup_directory()
            return output_dict

        # Get the dataset id
        dataset_id = self._get_dataset_id(str(atco_code), route_number, noc)
        if not dataset_id:  # happens when no valid dataset is found
            print('TimetableServiceEndPoint: No valid datasets found for the given ATCO code, route number, and NOC.')
            output_dict['remarks'] = 'No valid dataset id found for the given ATCO code, route number, and NOC. This might also be caused by a server error.'
            self._cleanup_directory()
            return output_dict

        # Using the given dataset id, download files
        files_name_list = self._download_and_validate_files(dataset_id, route_number)
        if not files_name_list:
            print('TimetableServiceEndPoint: No valid files are found for the given ATCO code, route number, and NOC.')
            output_dict['remarks'] = 'No valid datasets found for the given ATCO code, route number, and NOC. This might also be caused by a server error.'
            self._cleanup_directory()
            return output_dict

        # Process the downloaded files, identify the valid service at the given date and time, and process the timetables
        timetables_dict, stop_points_dict = self._process_timetables(files_name_list, date_to_search_from_ISO8601,
                                                                     coordinate_to_search_from)
        if not timetables_dict or not stop_points_dict:
            output_dict[
                'remarks'] = 'No valid services operate on the given date and time. Check the format of the given time, ' \
                             'or check if the given date is a public holiday.'
            self._cleanup_directory()
            return output_dict

        output_dict['closest_stops'] = timetables_dict['closest_stops']
        output_dict['timetables'] = timetables_dict['timetables']
        output_dict['stop_points'] = stop_points_dict

        self._cleanup_directory()

        if self._is_any_direction_timetable_empty(output_dict['timetables']):
            output_dict['remarks'] = 'No valid services are found. This might be due to the user location being too far from the bus route. Or no services are available at the given date and time.'

        return output_dict


    def _is_any_direction_timetable_empty(self, timetable_dict: dict) -> bool:

        for direction in timetable_dict:
            if timetable_dict[direction] == []:
                return True
        return False


    def _initialize_output_dict(self) -> dict:
        """

        Initializes the output dictionary for retrieving service timetable with empty values.

        :return: dictionary of empty values with a remark field
        """
        return {
            'closest_stops': {},
            'timetables': {},
            'stop_points': {},
            'remarks': None
        }

    def _download_and_validate_files(self, dataset_id: str,
                                     route_number: str) \
            -> List[AnyStr]:
        """

        Downloads the files for the given dataset id and route number, and validates the files by checking if the route number is present in the file name.

        :param dataset_id: id for the dataset under the BODS API
        :param route_number: name of the bus route
        :return: list of files that are valid for the given route number
        """
        files_name_list = TimetableServices().download_datasets_by_id(dataset_id=dataset_id)
        if not files_name_list: return []

        # Validate and add the directory path to the file names
        files_name_list = self._get_valid_files(file_list=files_name_list, required_token=route_number)
        files_name_list = [
            os.path.join(os.getcwd(), config.DIRECTORY_NAME_FOR_TEMPORARY_FILES_CONTAINING_BUS_TIMETABLES, file_name)
            for file_name in files_name_list]

        return files_name_list

    def _process_timetables(self, files_name_list: list,
                            date_to_search_from: str,
                            coordinate_to_search_from: Tuple[float, float]) \
            -> Tuple[dict, dict]:
        """

        Uses the downloaded files to (1) parse and create timetables (2) locate the closest stops

        :param files_name_list: list of validated files containing the relevant timetable data
        :param date_to_search_from: date and time at which the timetable is to be searched around
        :param coordinate_to_search_from: tuple of (latitude, longitude) from where the closest stops are to be found
        :return: two dictionaries, one for the closest stops and the other for the processed timetables
        """
        # Validate date
        date_time = self._validate_date(date_to_search_from)
        if not date_time:
            return {}, {}

        # Process timetables
        timetables_dict, stop_points_dict = self._generate_timetables(files_name_list, date_time)
        if not timetables_dict or not stop_points_dict:
            return {}, {}

        # Find closest stops and process timetables
        return self._locate_and_process_stops(timetables_dict, stop_points_dict, coordinate_to_search_from, date_time)

    def _validate_date(self, date_time_string_ISO8601: str) -> datetime:
        """

        Validates if the date string is in ISO8601 format.

        :param date_time_string_ISO8601: datetime string in ISO8601 format (YYYY-MM-DDTHH:MM:SS+00:00)
        :return: datetime object, None if invalid
        """
        try:
            return datetime.strptime(date_time_string_ISO8601, "%Y-%m-%dT%H:%M:%S%z")
        except ValueError:
            print(f"Timetable Service Endpoint: Invalid date format '{date_time_string_ISO8601}' is not in format '%Y-%m-%dT%H:%M:%S%z'")
            return None

    def _generate_timetables(self, files_name_list: list,
                             date_time: datetime) \
            -> Tuple[Dict, Dict]:
        """

        Parses and selects the timetable whose service operates on the given date and time.

        :param files_name_list: list of all files containing the timetable data for the relevant service
        :param date_time: datetime object of the date and time at which the timetable is to be searched
        :return: dictionary of timetables and dictionary of stop points
        """
        handler = timetable_parser.TimetableGenerator(timetable_files_list=files_name_list, date=date_time)
        return handler.process_timetables()

    def _locate_and_process_stops(self, timetables_dict: dict,
                                  stop_points_dict: dict,
                                  coordinate_to_search_from: Tuple[float, float],
                                  date_time: datetime) \
            -> Tuple[dict, dict]:
        """

        Locates the closest stops and labels the timetables for the given coordinate and date time by offset.

        :param timetables_dict: dictionary of all timetables
        :param stop_points_dict: dictionary of all stoppoints
        :param coordinate_to_search_from: (latitude, longitude) of location from which the nearest stops are to be found
        :param date_time: datetime object of the date and time at which the timetable is to be searched
        :return: Dictionary of closest stops, processed timetables and dictionary of all stop points
        """

        locator = stop_locator_and_timetable_sorter.StopLocatorAndTimetableSorter(stop_points_dict=stop_points_dict,
                                                                                  timetables_dict=timetables_dict)
        closest_stops = locator._get_closest_stop_group_info(user_coordinate=coordinate_to_search_from)
        processed_timetables = locator.process_timetables(coordinate_to_search_from, date_time)
        stop_points_dict = locator.get_stop_points_dict()

        return {
            'closest_stops': closest_stops,
            'timetables': processed_timetables
        }, stop_points_dict

    def _cleanup_directory(self) -> None:
        """
        Remove the temporary directory containing the downloaded files.

        :return: None
        """
        directory_to_remove = os.path.join(os.getcwd(),
                                           config.DIRECTORY_NAME_FOR_TEMPORARY_FILES_CONTAINING_BUS_TIMETABLES)
        self._remove_directory(directory_to_remove)

    def _get_dataset_id(self, atco_code: str, route_number: str, noc: str) -> str | None:
        """

        Retrieves the dataset id for the given atco code, route number, and NOC.

        :param atco_code: atco code for the local area
        :param route_number: name of the bus route
        :param noc: identifier for the bus operator
        :return: dataset id, None if not found
        """
        timetable_service = TimetableServices()
        datasets = timetable_service.retrieve_datasets_info_by_noc_and_operator(atco_code=int(atco_code),
                                                                                operator_noc=noc)
        # print('Datasets:', datasets)
        for dataset in datasets:
            # print(dataset)
            if route_number in dataset['lines']:
                return dataset['id']

        return None

    def _sort_dict(self, dictionary: Dict[str, Tuple[str, str]]) -> Dict[str, Tuple[str, str]]:
        """
        Sorts a dictionary by its keys.

        :param dictionary: dictionary to be sorted
        :return: sorted dictionary
        """
        sorted_dict = {}
        for key in sorted(dictionary):
            sorted_dict[key] = dictionary[key]
        return sorted_dict

    def _validate_atco_code(self, atco_code: str) -> int:
        """
        Validates the atco code.

        :param atco_code: atco code to be validated
        :return: validated atco code, -1 if invalid
        """
        if atco_code in ['', ' ', None]:
            print(f"Timetable Service Endpoint: Invalid ATCO code '{atco_code}'")

        elif len(atco_code) != 3:
            print(f"Timetable Service Endpoint: ATCO code '{atco_code}' is not of length 3")

        else:
            try:
                atco_code = int(atco_code)
                return atco_code
            except ValueError:
                print(f"Timetable Service Endpoint: ATCO code '{atco_code}' is not an integer")
        return -1

    def _get_valid_files(self, file_list: list, required_token: str) -> list:

        valid_files, invalid_files = [], []
        if file_list in [[], None]: return []

        for file_name in file_list:
            file_name_copy = file_name.replace('-', '_')
            file_name_tokens = file_name_copy.split('_')
            if required_token in file_name_tokens:
                valid_files.append(file_name)
            else:
                invalid_files.append(file_name)

        if valid_files != []:
            print('TimeTable Services Endpoint: Valid files:', valid_files)
            return valid_files
        else:
            return invalid_files

    def _remove_directory(self, directory_path: str) -> None:
        try:
            shutil.rmtree(directory_path)
            print(f'TimeTable Services Endpoint: Removed {directory_path}')
        except Exception as e:
            print(f'TimeTable Services Endpoint: Error removing {directory_path}: {e}')


if __name__ == '__main__':
    handler = TimetableServiceEndPoint()

    # test code for get_routes_from_atco_code (normal data)
    print(handler.get_routes_from_atco_code(atco_code='210'))

    # test code for get_timetable_by_atco_route_noc (normal data)
    services = handler.get_timetable_by_atco_route_noc(atco_code='210',
                                                       route_number='626',
                                                       noc='SULV',
                                                       date_to_search_from_ISO8601=f"{datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%S')}+00:00",
                                                       coordinate_to_search_from=(51.735461,-0.313465)
                                                       )



    print(services)
