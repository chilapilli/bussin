from datetime import datetime
from typing import Dict, Any, List , Tuple, Optional
import utils.LocationKDTree


class ServiceTagger:
    """
    Class take in a timetable and a stop live location as arguments
    Compares each bus location to all timetables to match each vehicle to a relevant servce
    """

    def __init__(self, vehicle_locations: list, timetable: dict):
        """
        Performs no action, only initializes class attributes

        :param vehicle_locations: list of dictionaries, each containing the information of vehicle locations etc.
        :param timetable: list of dictioanries, each have (1) arrival_times_vector (2) stop_points (3) major stops
        """

        if not isinstance(vehicle_locations, list):
            print(f"Entry {vehicle_locations} is not a list")
            self.vehicle_locations = []
        else: self.vehicle_locations = vehicle_locations

        if not isinstance(timetable, dict):
            print(f"Entry {timetable} is not a dictionary")
            self.timetables = {}
            self.stop_points_dict = {}
        else:
            self.timetables = timetable['timetables']
            self.stop_points_dict = timetable['stop_points']


    def tag_buses(self) -> Dict[str, Any]:
        """
        Class endpoint. Tags each vehicle by the offset of its corressponding service

        :return: Dictionary containing {'Remarks': error message if error occured, 'response': list of tagged vehicles}
        """
        tagged_vehicles = []

        for direction, direction_timetable in self.timetables.items():

            # print(f'Processing direction - {direction}')

            direction_timetable = self._break_each_timetable_stop_points_into_pairwise_sets(direction_timetable=direction_timetable)
            vehicle_locations = self._filter_vehicle_locations_by_direction(direction=direction)  # get only vehicles travelling in this direction
            stop_points_with_coordinates = self._get_stop_points_with_coordinates(direction_timetable=direction_timetable)
            kd_tree = self._build_kd_tree(stop_points_with_coordinates=stop_points_with_coordinates)

            tagging_failed = []
            for vehicle in vehicle_locations:

                print(f"Processing vehicle {vehicle['vehicle_unique_id']}")
                tags = self._tag_vehicle_with_nearest_stops(vehicle=vehicle, kd_tree=kd_tree, direction_timetable=direction_timetable)

                if tags == []: # tagging failed for a parituclar vehicle

                    print(f"Tagging failed for vehicle {vehicle['vehicle_unique_id']}.")
                    tagging_failed.append(vehicle)
                    return {'remarks': 'Tagging unsuccessful',
                    'response': self.vehicle_locations }  # original info returned

                else:
                    tags = sorted(tags, key=lambda x:x["time_difference"])
                    # print(f'Extracting primary and secndary tags for vehicle - {vehicle["vehicle_unique_id"]}')

                    if len(tags) == 2:
                        vehicle['primary_tag'] = tags[0]  # the most likely service that vehicle corressponds to
                        vehicle['secondary_tag'] = tags[1]  # the 2nd most likely service
                    elif len(tags) == 1:
                        vehicle['primary_tag'] = tags[0]
                    else:
                        return {'remarks': 'Tagging unsuccessful', 'response': self.vehicle_locations} # original info returned

                    # print(vehicle['primary_tag']['time_difference'])
                    if vehicle['primary_tag']['time_difference'] > 60:
                        vehicle.pop('primary_tag', None)
                        vehicle.pop('secondary_tag', None)
                        tagging_failed.append(vehicle)


            # print(f'Service Tagger - vehicles to be tagged for direction {direction} - \n {vehicle_locations} \n')
            vehicle_locations = [vehicle for vehicle in vehicle_locations if vehicle not in tagging_failed]
            primary_tag_dict = self._create_primary_tag_dict(vehicle_locations=vehicle_locations)

            if not self._is_tagging_successful(primary_tag_dict=primary_tag_dict):
                return {'remarks': 'Tagging unsuccessful. Some vehicles are too close to each other and they do not match the timetable patterns. Refer to live location of all buses', 'response': self.vehicle_locations} # original info returned

            successfully_tagged_vehicles = self._finalize_tagged_vehicles(vehicle_locations=vehicle_locations)
            # print(f'Service Tagger - vehicles are successfully tagged as - \n {successfully_tagged_vehicles}')
            # print(f'Service Tagger - vehicles that are not successfully tagged are - \n {tagging_failed}')
            tagged_vehicles.extend(successfully_tagged_vehicles)
            tagged_vehicles.extend(tagging_failed)

        print('Service Tagger - Tagging successful')
        return {'remarks': None, 'response': tagged_vehicles}


    def _filter_vehicle_locations_by_direction(self, direction: str):
        """
        Extracts all vehicles that travel in a particular direction

        :param direction:
        :return:
        """
        return [vehicle for vehicle in self.vehicle_locations if vehicle['direction_ref'].lower() == direction]

    def _get_stop_points_with_coordinates(self, direction_timetable: list):
        """

        Extracts all stop points in a list of timetables and fetches their latitude/ longitude

        :param direction_timetable: list of dictionary of timetables
        :return: dictionary of coordinates, e.g., {'AT001200234': {'latitude': 52.4322, 'longitude': -0.1441}, ...}
        """
        stop_points = self._extract_bus_stop_points(direction_timetable=direction_timetable)
        return self._extract_bus_stop_coordinates(stop_points_atco_list=stop_points)

    def _build_kd_tree(self, stop_points_with_coordinates: dict) -> 'ServiceKDTree':
        """

        Call ServiceKDTree module to build kd tree for a particular list of coordinates

        :param stop_points_with_coordinates: dictionary of stop points, key = stop_point_ref, value = {'latitude': -23123432, 'longitude': -21321}, ...}
        :return: instance of ServiceKDTree
        """
        return ServiceKDTree(stop_points_with_coordinates)

    def _break_each_timetable_stop_points_into_pairwise_sets(self, direction_timetable: list) -> list:
        """
        Iterate through the timetable for a particular direction (a list), extracts the stop_points (in order) and break them down into pairwise sets

        :param direction_timetable: list of timetables for a particular direction
        :return: equivalent list of timetables with pairwise sets
        """
        for timetable in direction_timetable:
            timetable['stop_points_pairwise_sets'] = self._pairwise_sets(unpaired_list=timetable['stop_points'])
        return direction_timetable

    def _tag_vehicle_with_nearest_stops(self, vehicle: dict, kd_tree: 'ServiceKDTree', direction_timetable: list):
        """
        Tag a vehicle with the nearest stops and return the primary and secondary tags.

        :param vehicle: Dictionary containing vehicle information
        :param kd_tree: Instance of ServiceKDTree
        :param direction_timetable: List of dictionaries containing timetable information for a direction.
        :return: List of dictionaries containing primary and secondary tags
        """
        tagged_services = {}
        vehicle_coordinates = self._get_vehicle_coordinates(vehicle=vehicle)
        nearest_stops = self._get_nearest_stops(kd_tree=kd_tree, vehicle_location=vehicle_coordinates, number_of_nearest_stops=3)
        nearest_stops_pairwise_sets = self._pairwise_sets(unpaired_list=nearest_stops)

        # tag each vehicle
        for service_timetable in direction_timetable:
            # self._find_matching_pairwise_sets_for_service_timetable(service_timetable=service_timetable, nearest_stops_pairwise_sets=nearest_stops_pairwise_sets, tagged_services=tagged_services)
            index, pair = self._find_matching_pairwise_sets_for_service_timetable(service_timetable=service_timetable, nearest_stops_pairwise_sets=nearest_stops_pairwise_sets)

            if index is None or pair is None:  # index 0 is a valid match
                print(f"Service Tagger: Tagging failed for vehicle {vehicle['vehicle_unique_id']}.")
                return []

            self._add_tagged_service(service_timetable=service_timetable, index=index, pair=pair, tagged_services=tagged_services)


        # find the first service that is late & the first that is early -> the corressponding service has to be either
        time_offsets = sorted(tagged_services.keys())
        # print('Service Tagger: Recorded time_offsets:', time_offsets)
        # print(f'All tagged services: {tagged_services}')

        differences = self._extract_least_positive_and_negative(sorted_lst=time_offsets)

        return [self._create_tagged_service(tagged_services=tagged_services, difference=difference) for difference in differences]


    def _get_vehicle_coordinates(self, vehicle: dict) -> dict:
        """

        Get latitude and longitude info out of the dictionary of vehicle info

        :param vehicle: dictionary of all vehicle info
        :return: dictionary of latitude and longitude
        """
        return {'latitude': vehicle['latitude'], 'longitude': vehicle['longitude']}

    def _find_matching_pairwise_sets_for_service_timetable(self, service_timetable: dict, nearest_stops_pairwise_sets: list) -> Tuple[Optional[int], Optional[List]]:
        """

        Tag a service timetable with the nearest stops around the vehicle

        :param service_timetable: dictionary of one paritcular service
        :param nearest_stops_pairwise_sets: list of pairwise stops of the nearest stops
        :param tagged_services: dictionary to store the tagged services
        :return: None
        """
        for closest_pair in nearest_stops_pairwise_sets:
            # check if a particular set is in any possible route links in the route
            for index, pair in enumerate(service_timetable['stop_points_pairwise_sets']):
                if pair == closest_pair: # can get the time at which it should arrive at that stop with index
                    return index, pair

        print(f'Unable to find matching correspondence for service timetable for nearest stops: {nearest_stops_pairwise_sets}.')
        return None, None

    def _add_tagged_service(self, service_timetable: dict, index: int, pair: set, tagged_services: dict) -> None:
        """
        Adds a tagged service to the tagged_service dictionary

        :param service_timetable: dictionary containingtimetbale info for a particular service
        :param index: index of the closest pair of stops that is matched in the service timetable
        :param pair: the matched set pair
        :param tagged_services: dictionary for storing all the tagged services
        :return: None
        """
        # get the scheduled arrival time
        scheduled_arrival_time_str = service_timetable['arrival_times_vector'][index]
        arrival_time = datetime.strptime(scheduled_arrival_time_str, '%H:%M').time()
        scheduled_time = datetime.combine(datetime.today(), arrival_time) # + timedelta(hours=1)

        current_time_offset = round((scheduled_time - datetime.now()).total_seconds() / 60)
        service_offset = service_timetable['offsets']
        route_link = list(pair)
        tagged_services[current_time_offset] = {
            'offsets': service_offset,
            'route_link': route_link,
            'nearest_stops': [self.stop_points_dict[stop_point_ref] for stop_point_ref in route_link]
        }

    def _create_primary_tag_dict(self, vehicle_locations: list) -> dict:
        """

        Creates dictionary of primary tags for all vehicles

        :param vehicle_locations: list of dictionaries with vehicle info
        :return: dictionary, key = offset, value = vehicle info dict
        """
        primary_tag_dict = {}
        for vehicle in vehicle_locations:
            primary_tag = vehicle['primary_tag']
            offsets = primary_tag['offsets']
            time_difference = primary_tag['time_difference']

            # check if the offset (i.e., the same service on the timetable) has already been tagged
            if offsets in primary_tag_dict:
                existing_vehicle = primary_tag_dict[offsets]
                existing_time_difference = existing_vehicle['primary_tag']['time_difference']

                if time_difference < existing_time_difference: # the one with a smaller time difference gets to keep its primary tag// the other vehicle swaps its tags
                    vehicle['primary_tag'] = primary_tag
                    existing_vehicle['primary_tag'], existing_vehicle['secondary_tag'] = existing_vehicle.get(
                        'secondary_tag'), existing_vehicle['primary_tag']

                else:
                    vehicle['primary_tag'], vehicle['secondary_tag'] = vehicle.get('secondary_tag'), vehicle['primary_tag']
            else:
                primary_tag_dict[offsets] = vehicle

        return primary_tag_dict

    def _is_tagging_successful(self, primary_tag_dict: dict) -> bool:
        """
        Determines if the tagging was successful by checking if all vehicles have a primary tag

        :param primary_tag_dict: dictionary of all primary tags for each vehicle
        :return: boolean, True if the tagging process is successful (resulted in no empty primary keys)
        """
        for offsets, vehicle in primary_tag_dict.items():
            if vehicle['primary_tag'] is None: return False
        return True

    def _finalize_tagged_vehicles(self, vehicle_locations: list) -> list:
        """
        Finalizes the tagged vehicles by removing secondary tags and updating primary tags.

        :param vehicle_locations: List of dictionaries containing vehicle information.
        :return: List of dictionaries with finalized tagged vehicles.
        """
        tagged_vehicles = []
        for vehicle in vehicle_locations:

            vehicle.pop('secondary_tag', None)
            vehicle.update(vehicle.pop('primary_tag'))
            tagged_vehicles.append(vehicle)

        return tagged_vehicles

    def _pairwise_sets(self, unpaired_list: list) -> list:
        """
        Break a list into pairwise sets, e.g., [1, 2, 3, 4] becomes [{1, 2}, {2, 3}, {3, 4}]
        Used to allow quick comparison of two elements are present in a list as adjacent elements as sets are unordered

        :param unpaired_list: list of elements that are not paired into sets
        :return: equivalent list of sets with every two element in a set
        """
        return [{unpaired_list[i], unpaired_list[i + 1]} for i in range(len(unpaired_list) - 1)]

    def _extract_bus_stop_points(self, direction_timetable: list) -> list:
        """
        Extracts all unique stop points from the timetable for a given direction

        :param direction_timetable: list of dictionaries with timetables for a given direction
        :return: list of unique stop point atco codes
        """
        stop_points_list = []
        for service in direction_timetable: stop_points_list += service['stop_points']
        return list(set(stop_points_list))

    def _extract_bus_stop_coordinates(self, stop_points_atco_list: list) -> dict:
        """
        Extracts cooridnates from a list of stop point codes thorugh self.stop_points_dict

        :param stop_points_atco_list: list of stop point reference codes
        :return: dictionary of coordinates,e.g., {atco_code, (51.7312, -0.1133)}
        """
        return {
            stop_point: (self.stop_points_dict[stop_point]['Latitude'], self.stop_points_dict[stop_point]['Longitude'])
            for stop_point in stop_points_atco_list}

    def _get_nearest_stops(self, kd_tree: 'ServiceKDTree', vehicle_location: dict, number_of_nearest_stops: int) -> list:
        """
        Get the nearest stops to a vehicle location using the ServiceKDTree class

        :param kd_tree: Instance of ServiceKDTree.
        :param vehicle_location: Dictionary containing the latitude and longitude of the vehicle.
        :param number_of_nearest_stops: Number of nearest stops to find.
        :return: List of nearest stops atco-codes
        """
        if not isinstance(kd_tree, ServiceKDTree):
            raise TypeError("kd_tree must be an instance of ServiceKDTree")
        return kd_tree.query_n_nearest_stop(
            coordinate=(vehicle_location['latitude'], vehicle_location['longitude']),
            n=number_of_nearest_stops
        )

    def _extract_least_positive_and_negative(self, sorted_lst: list) -> list:
        """
        Extracts the least positive and least negative values from a sorted list

        :param sorted_lst: Sorted list of numbers
        :return: List containing the least positive and least negative values
        """

        if len(sorted_lst) < 2: return list(sorted_lst)  # zero or one candidate service -> nothing to compare

        least_positive, least_negative = float('inf'), float('-inf')
        for num in sorted_lst:
            if num > 0 and num < least_positive: least_positive = num
            elif num < 0 and num > least_negative: least_negative = num

        if least_negative == float('-inf'): least_negative = min(sorted_lst[1:])
        if least_positive == float('inf'): least_positive = max(sorted_lst[:-1])

        return [least_positive, least_negative] if abs(least_negative) > least_positive else [least_negative, least_positive]

    def _create_tagged_service(self, tagged_services: dict, difference: int) -> dict:
        """
        Creates a tagged service dictionary with status and time difference

        :param tagged_services: dict containing tagged services
        :param difference: time difference between the scheduled and current time (in minutes)
        :return: dict containing the tagged service with status and time difference.
        """
        # print('create_tagged_service_called')
        if difference > 0:
            return tagged_services[difference] | {'status': 'early', 'time_difference': abs(difference)}

        elif difference == 0:
            return tagged_services[difference] | {'status': 'on time', 'time_difference': abs(difference)}

        else:
            return tagged_services[difference] | {'status': 'late', 'time_difference': abs(difference)}


class ServiceKDTree:
    def __init__(self, stop_points_coordinates: dict):
        """
        initialize class with stop points coordinates and builds KD Tree

        :param stop_points_coordinates: Dictionary of stop points with their coordinates
        """
        self.stop_points_coordinates = stop_points_coordinates
        self.stop_points_list = list(stop_points_coordinates.keys())
        self.coordinates_list = list(stop_points_coordinates.values())
        self.kd_tree = utils.LocationKDTree.KDTree(self.coordinates_list)

    def query_n_nearest_stop(self, coordinate: tuple, n: int) -> list:
        """
        queries the KDTree to find the n nearest stops to a given coordinate.

        :param coordinate: tuple containing the latitude and longitude of the vehicle.
        :param n: number of nearest stops to find
        :return: list of stop point references for the n nearest stops.
        """
        result = self.kd_tree.query(coordinate, n)
        return [self.stop_points_list[index] for index in result['indices']]


if __name__ == '__main__':

    vehicle_location = [{'recorded_at_time': '2024-09-02T13:30:51+00:00', 'direction_ref': 'outbound', 'published_line_name': '357', 'operator_ref': 'RRTR', 'vehicle_unique_id': 'Y23 RRT', 'latitude': 51.717598, 'longitude': -0.281075, 'origin_ref': '210021500561', 'origin_name': 'Broadstone Road', 'destination_ref': '210021004235', 'destination_name': 'Elstree & Borehamwood Railway Station', 'recorded_minutes_ago': 1, 'make': None, 'colour': None}, {'recorded_at_time': '2024-09-02T13:31:14+00:00', 'direction_ref': 'inbound', 'published_line_name': '357', 'operator_ref': 'RRTR', 'vehicle_unique_id': 'Y26 RRT', 'latitude': 51.720946, 'longitude': -0.292755, 'origin_ref': '210021004250', 'origin_name': 'Elstree & Borehamwood Railway Station', 'destination_ref': '210021500561', 'destination_name': 'Broadstone Road', 'recorded_minutes_ago': 1, 'make': None, 'colour': None}, {'recorded_at_time': '2024-09-02T13:31:23+00:00', 'direction_ref': 'inbound', 'published_line_name': '357', 'operator_ref': 'RRTR', 'vehicle_unique_id': 'Y28 RRT', 'latitude': 51.818511, 'longitude': -0.316636, 'origin_ref': '210021004250', 'origin_name': 'Elstree & Borehamwood Railway Station', 'destination_ref': '210021500260', 'destination_name': 'The George PH', 'recorded_minutes_ago': 0, 'make': None, 'colour': None}, {'recorded_at_time': '2024-09-02T13:31:18+00:00', 'direction_ref': 'outbound', 'published_line_name': '357', 'operator_ref': 'RRTR', 'vehicle_unique_id': 'Y29 RRT', 'latitude': 51.828203, 'longitude': -0.352311, 'origin_ref': '210021500561', 'origin_name': 'Broadstone Road', 'destination_ref': '210021004235', 'destination_name': 'Elstree & Borehamwood Railway Station', 'recorded_minutes_ago': 0, 'make': None, 'colour': None}]
    timetable = {'closest_stops': {'210021504640': {'CommonName': 'Drakes Drive', 'Longitude': -0.312469, 'Latitude': 51.737484}, '210021507200': {'CommonName': 'Drakes Drive', 'Longitude': -0.313147, 'Latitude': 51.737575}}, 'timetables': {'inbound': [{'arrival_time': '08:15', 'arrival_times_vector': ['07:12', '07:12', '07:13', '07:14', '07:15', '07:17', '07:17', '07:19', '07:20', '07:21', '07:22', '07:23', '07:24', '07:26', '07:28', '07:29', '07:30', '07:32', '07:32', '07:33', '07:35', '07:36', '07:38', '07:38', '07:39', '07:41', '07:42', '07:44', '07:45', '07:48', '07:50', '07:51', '07:52', '07:53', '07:53', '07:54', '07:55', '07:56', '07:57', '07:59', '08:01', '08:02', '08:03', '08:04', '08:06', '08:08', '08:09', '08:10', '08:12', '08:13', '08:15', '08:16', '08:20', '08:23', '08:25', '08:26', '08:28', '08:31', '08:32', '08:34', '08:36', '08:42', '08:44', '08:46', '08:48', '08:49', '08:50', '08:51', '08:51', '08:52', '08:52', '08:55', '08:56', '08:58', '08:59', '08:59', '09:00', '09:01', '09:02', '09:04', '09:05', '09:06', '09:07', '09:07', '09:09', '09:09', '09:10', '09:10', '09:11', '09:11', '09:12', '09:13', '09:14', '09:14', '09:14', '09:15', '09:16', '09:17', '09:17', '09:19', '09:20', '09:21'], 'stop_points': ['210021002350', '210021004670', '210021004680', '210021002060', '210021002090', '210021003000', '210021004120', '210021002667', '210021004140', '210021002945', '210021002950', '210021002955', '210021003620', '210021003990', '210021003992', '210021003995', '210021003996', '210021003997', '210021004105', '210021004110', '210021007210', '210021007220', '210021007230', '210021007355', '210021007345', '210021007325', '210021007240', '210021007250', '210021006840', '210021007260', '210021001346', '210021506960', '210021504965', '210021506970', '210021507000', '210021504950', '210021504955', '210021507020', '210021507040', '210021504815', '210021504835', '210021504845', '210021504825', '210021504805', '210021507050', '210021507060', '210021507120', '210021507140', '210021507160', '210021507180', '210021507200', '210021507220', '210021507240', '210021507260', '210021504534', '210021504530', '210021506795', '210021506775', '210021506800', '210021506820', '210021508500', '210021509460', '210021509480', '210021509500', '210021509520', '210021509960', '210021509980', '210021510020', '210021510040', '210021510060', '210021510080', '210021510100', '210021510160', '210021510180', '210021501571', '210021510200', '210021510250', '210021510260', '210021510340', '210021510360', '210021510380', '210021510400', '210021510420', '210021510440', '210021510500', '210021510520', '210021510540', '210021510560', '210021510570', '210021510580', '210021510480', '210021510600', '210021510620', '210021500110', '210021500120', '210021500170', '210021500180', '210021500185', '210021500190', '210021500200', '210021500220', '210021500260'], 'major_stops': [True, False, False, False, False, False, False, True, False, False, False, False, True, False, False, False, False, True, False, False, True, False, True, False, True, False, False, False, False, False, False, False, True, False, False, False, False, False, True, False, False, True, False, False, False, False, True, False, False, False, False, True, False, False, False, False, True, False, False, False, True, False, False, False, True, False, False, False, False, True, False, False, True, False, False, False, False, True, False, False, False, True, False, False, False, False, False, True, False, False, True, False, False, True, False, False, False, False, True, False, False, True], 'operator_info': {'tkt_oid': {'NationalOperatorCode': 'RRTR', 'OperatorShortName': 'Red Rose Travel'}}, 'offsets': -1}, {'arrival_time': '14:44', 'arrival_times_vector': ['14:00', '14:02', '14:05', '14:05', '14:06', '14:07', '14:08', '14:09', '14:10', '14:11', '14:11', '14:12', '14:13', '14:13', '14:14', '14:15', '14:16', '14:17', '14:17', '14:18', '14:19', '14:20', '14:21', '14:22', '14:24', '14:25', '14:26', '14:27', '14:28', '14:28', '14:29', '14:29', '14:30', '14:31', '14:32', '14:34', '14:34', '14:35', '14:36', '14:37', '14:38', '14:39', '14:40', '14:41', '14:43', '14:44', '14:45', '14:47', '14:48', '14:50', '14:50', '14:51', '14:54', '14:55', '14:57', '14:59', '15:11', '15:13', '15:14', '15:15', '15:20', '15:23', '15:24', '15:24', '15:25', '15:25', '15:28', '15:30', '15:32', '15:33', '15:34', '15:35', '15:36', '15:37', '15:39', '15:40', '15:41', '15:42', '15:42', '15:44', '15:44', '15:45', '15:45', '15:46', '15:46', '15:47', '15:48', '15:49', '15:49', '15:49', '15:50', '15:51', '15:52', '15:52', '15:56', '15:58', '16:00', '16:02', '16:03', '16:04', '16:05', '16:06', '16:07', '16:07', '16:08', '16:09'], 'stop_points': ['210021004250', '210021004120', '210021002667', '210021004140', '210021002945', '210021002950', '210021002955', '210021003620', '210021003990', '210021003992', '210021003995', '210021003996', '210021003997', '210021004105', '210021004110', '210021007210', '210021007220', '210021007230', '210021007355', '210021007345', '210021007325', '210021007240', '210021007250', '210021006840', '210021007260', '210021001346', '210021506960', '210021504965', '210021506970', '210021507000', '210021504950', '210021504955', '210021507020', '210021507040', '210021504815', '210021504835', '210021504845', '210021504825', '210021504805', '210021507050', '210021507060', '210021507120', '210021507140', '210021507160', '210021507180', '210021507200', '210021507220', '210021507240', '210021507260', '210021504534', '210021504530', '210021506795', '210021506775', '210021506800', '210021506820', '210021508500', '210021509460', '210021509480', '210021509500', '210021509520', '210021501910', '210021509980', '210021510020', '210021510040', '210021510060', '210021510080', '210021510100', '210021510160', '210021510180', '210021501571', '210021510200', '210021510250', '210021510260', '210021510340', '210021510360', '210021510380', '210021510400', '210021510420', '210021510440', '210021510500', '210021510520', '210021510540', '210021510560', '210021510570', '210021510580', '210021510480', '210021510600', '210021510620', '210021500110', '210021500120', '210021500170', '210021500180', '210021500185', '210021500190', '210021500200', '210021500220', '210021500260', '210021500660', '210021500680', '210021500700', '210021500460', '210021500520', '210021500526', '210021500536', '210021500540', '210021500561'], 'major_stops': [True, False, True, False, False, False, False, True, False, False, False, False, True, False, False, True, False, True, False, True, False, False, False, False, False, False, False, True, False, False, False, False, False, True, False, False, True, False, False, False, False, True, False, False, False, False, True, False, False, False, False, True, False, False, False, True, False, False, False, True, True, False, False, False, True, False, False, True, False, False, False, False, True, False, False, False, True, False, False, False, False, False, True, False, False, True, False, False, True, False, False, False, False, True, False, False, True, False, False, True, False, False, False, False, False, True], 'operator_info': {'tkt_oid': {'NationalOperatorCode': 'RRTR', 'OperatorShortName': 'Red Rose Travel'}}, 'offsets': 0}, {'arrival_time': '15:54', 'arrival_times_vector': ['15:00', '15:02', '15:05', '15:06', '15:14', '15:15', '15:16', '15:17', '15:18', '15:18', '15:19', '15:20', '15:20', '15:21', '15:23', '15:24', '15:25', '15:26', '15:27', '15:28', '15:29', '15:30', '15:31', '15:33', '15:34', '15:35', '15:36', '15:37', '15:37', '15:38', '15:38', '15:39', '15:40', '15:41', '15:43', '15:44', '15:45', '15:46', '15:47', '15:48', '15:49', '15:50', '15:51', '15:53', '15:54', '15:55', '15:57', '16:00', '16:01', '16:02', '16:03', '16:06', '16:07', '16:09', '16:11', '16:16', '16:18', '16:19', '16:20', '16:21', '16:22', '16:23', '16:24', '16:25', '16:25', '16:28', '16:30', '16:32', '16:33', '16:34', '16:35', '16:36', '16:37', '16:39', '16:40', '16:41', '16:42', '16:42', '16:44', '16:44', '16:45', '16:45', '16:46', '16:46', '16:47', '16:48', '16:49', '16:49', '16:49', '16:50', '16:51', '16:52', '16:52', '16:56', '16:58', '17:00', '17:02', '17:03', '17:04', '17:05', '17:06', '17:07', '17:07', '17:08', '17:09'], 'stop_points': ['210021004250', '210021004120', '210021002667', '210021004140', '210021002950', '210021002955', '210021003620', '210021003990', '210021003992', '210021003995', '210021003996', '210021003997', '210021004105', '210021004110', '210021007210', '210021007220', '210021007230', '210021007355', '210021007345', '210021007325', '210021007240', '210021007250', '210021006840', '210021007260', '210021001346', '210021506960', '210021504965', '210021506970', '210021507000', '210021504950', '210021504955', '210021507020', '210021507040', '210021504815', '210021504835', '210021504845', '210021504825', '210021504805', '210021507050', '210021507060', '210021507120', '210021507140', '210021507160', '210021507180', '210021507200', '210021507220', '210021507240', '210021507260', '210021504534', '210021504530', '210021506795', '210021506775', '210021506800', '210021506820', '210021508500', '210021509460', '210021509480', '210021509500', '210021509520', '210021509960', '210021509980', '210021510020', '210021510040', '210021510060', '210021510080', '210021510100', '210021510160', '210021510180', '210021501571', '210021510200', '210021510250', '210021510260', '210021510340', '210021510360', '210021510380', '210021510400', '210021510420', '210021510440', '210021510500', '210021510520', '210021510540', '210021510560', '210021510570', '210021510580', '210021510480', '210021510600', '210021510620', '210021500110', '210021500120', '210021500170', '210021500180', '210021500185', '210021500190', '210021500200', '210021500220', '210021500260', '210021500660', '210021500680', '210021500700', '210021500460', '210021500520', '210021500526', '210021500536', '210021500540', '210021500561'], 'major_stops': [True, False, True, False, False, False, True, False, False, False, False, True, False, False, True, False, True, False, True, False, False, False, False, False, False, False, True, False, False, False, False, False, True, False, False, True, False, False, False, False, True, False, False, False, False, True, False, False, False, False, True, False, False, False, True, False, False, False, True, False, False, False, False, True, False, False, True, False, False, False, False, True, False, False, False, True, False, False, False, False, False, True, False, False, True, False, False, True, False, False, False, False, True, False, False, True, False, False, True, False, False, False, False, False, True], 'operator_info': {'tkt_oid': {'NationalOperatorCode': 'RRTR', 'OperatorShortName': 'Red Rose Travel'}}, 'offsets': 1}], 'outbound': [{'arrival_time': '07:36', 'arrival_times_vector': ['07:25', '07:26', '07:28', '07:29', '07:30', '07:31', '07:32', '07:35', '07:36', '07:39', '07:41', '07:42', '07:42', '07:43', '07:44', '07:47', '07:48', '07:49', '07:50', '07:51', '07:52', '07:54', '07:55', '07:58', '08:00', '08:02', '08:03', '08:04', '08:06', '08:08', '08:09', '08:11', '08:12', '08:14', '08:14', '08:15', '08:15', '08:16', '08:16', '08:17', '08:18', '08:20', '08:20', '08:21', '08:22', '08:23', '08:24', '08:25', '08:26', '08:29', '08:31', '08:32', '08:34'], 'stop_points': ['210021503240', '210021505080', '210021505100', '210021504535', '210021504560', '210021504580', '210021504600', '210021504620', '210021504640', '210021504680', '210021504700', '210021504780', '210021504800', '210021504820', '210021504815', '210021504850', '210021504860', '210021504880', '210021504890', '210021504900', '210021504920', '210021504940', '210021001348', '210021007300', '210021005060', '210021007310', '210021007265', '210021007270', '210021007275', '210021007410', '210021007340', '210021007350', '210021002590', '210021002600', '210021002790', '210021002795', '210021002800', '210021002815', '210021002820', '210021002825', '210021003820', '210021003840', '210021003040', '210021003050', '210021003060', '210021002640', '210021002650', '210021002660', '210021002670', '210021002680', '210021004720', '210021004770', '210021002350'], 'major_stops': [True, False, False, False, False, False, False, True, False, False, False, True, False, False, False, True, False, False, False, False, False, False, False, False, False, False, False, False, True, True, False, True, False, False, True, False, False, False, False, True, False, False, False, False, False, False, False, False, False, False, False, False, True], 'operator_info': {'tkt_oid': {'NationalOperatorCode': 'RRTR', 'OperatorShortName': 'Red Rose Travel'}}, 'offsets': -2}, {'arrival_time': '09:00', 'arrival_times_vector': ['07:25', '07:26', '07:27', '07:27', '07:28', '07:28', '07:29', '07:30', '07:31', '07:32', '07:38', '07:39', '07:40', '07:42', '07:43', '07:44', '07:44', '07:45', '07:46', '07:46', '07:47', '07:48', '07:49', '07:49', '07:50', '07:50', '07:51', '07:51', '07:52', '07:53', '07:54', '07:56', '07:57', '08:01', '08:02', '08:03', '08:03', '08:04', '08:05', '08:07', '08:11', '08:12', '08:13', '08:14', '08:16', '08:22', '08:27', '08:29', '08:31', '08:35', '08:38', '08:45', '08:47', '08:51', '08:53', '08:54', '08:55', '08:56', '08:59', '09:00', '09:02', '09:04', '09:05', '09:06', '09:07', '09:07', '09:11', '09:12', '09:13', '09:14', '09:15', '09:16', '09:18', '09:19', '09:20', '09:22', '09:23', '09:24', '09:25', '09:26', '09:28', '09:29', '09:30', '09:31', '09:33', '09:33', '09:34', '09:34', '09:35', '09:36', '09:37', '09:37', '09:39', '09:41', '09:43', '09:45', '09:46', '09:48'], 'stop_points': ['210021500700', '210021500460', '210021500520', '210021500526', '210021500536', '210021500540', '210021500561', '210021500566', '210021511260', '210021511060', '210021511520', '210021511540', '210021511560', '210021511570', '210021511580', '210021511590', '210021511613', '210021511615', '210021511620', '210021501120', '210021501130', '210021501150', '210021501170', '210021501180', '210021501200', '210021501220', '210021501290', '210021501300', '210021501320', '210021501340', '210021501360', '210021501380', '210021501400', '210021501500', '210021501510', '210021501560', '210021501570', '210021501580', '210021501600', '210021501660', '210021501680', '210021501700', '210021501720', '210021501740', '210021501780', '210021501910', '210021502280', '210021502300', '210021502320', '210021502340', '210021503240', '210021505080', '210021505100', '210021505170', '210021504535', '210021504560', '210021504580', '210021504600', '210021504620', '210021504640', '210021504680', '210021504700', '210021504780', '210021504800', '210021504820', '210021504815', '210021504850', '210021504860', '210021504880', '210021504890', '210021504900', '210021504920', '210021504940', '210021001348', '210021007300', '210021005060', '210021007310', '210021007265', '210021007270', '210021007275', '210021007410', '210021007340', '210021007350', '210021002590', '210021002600', '210021002790', '210021002795', '210021002800', '210021002815', '210021002820', '210021002825', '210021003820', '210021003840', '210021002670', '210021002680', '210021004720', '210021004770', '210021002350'], 'major_stops': [True, False, False, False, False, False, True, False, False, True, True, False, False, True, False, False, False, False, True, False, False, False, False, True, False, False, False, False, False, False, True, False, False, True, False, False, False, False, True, False, False, True, False, False, False, True, True, False, False, False, True, False, False, True, False, False, False, False, True, False, False, False, True, False, False, False, True, False, False, False, False, False, False, False, False, False, False, False, False, True, True, False, True, False, False, True, False, False, False, False, True, False, False, False, False, False, False, True], 'operator_info': {'tkt_oid': {'NationalOperatorCode': 'RRTR', 'OperatorShortName': 'Red Rose Travel'}}, 'offsets': -1}]}, 'stop_points': {'210021500561': {'CommonName': 'Broadstone Road', 'Longitude': -0.338536, 'Latitude': 51.804244}, '210021500700': {'CommonName': 'The Plough and Harrow PH', 'Longitude': -0.34512, 'Latitude': 51.80743}, '210021500460': {'CommonName': 'Longfield Road', 'Longitude': -0.341075, 'Latitude': 51.806987}, '210021500520': {'CommonName': 'Paddock Wood', 'Longitude': -0.332712, 'Latitude': 51.804441}, '210021500526': {'CommonName': 'Tiverton Court', 'Longitude': -0.332857, 'Latitude': 51.803265}, '210021500536': {'CommonName': 'Eastcote Drive', 'Longitude': -0.336565, 'Latitude': 51.801834}, '210021500540': {'CommonName': 'Burnsall Place', 'Longitude': -0.340243, 'Latitude': 51.801984}, '210021500566': {'CommonName': 'Barons Row', 'Longitude': -0.336536, 'Latitude': 51.804585}, '210021511260': {'CommonName': 'Longfield Road', 'Longitude': -0.341282, 'Latitude': 51.806873}, '210021511060': {'CommonName': 'The Plough and Harrow PH', 'Longitude': -0.344939, 'Latitude': 51.807221}, '210021500680': {'CommonName': 'Crabtree Lane', 'Longitude': -0.348998, 'Latitude': 51.809274}, '210021511520': {'CommonName': 'The George PH', 'Longitude': -0.355285, 'Latitude': 51.814677}, '210021511540': {'CommonName': 'Old Cock Inn', 'Longitude': -0.357291, 'Latitude': 51.816962}, '210021500660': {'CommonName': 'Harpenden House Hotel', 'Longitude': -0.351853, 'Latitude': 51.811724}, '210021500260': {'CommonName': 'The George PH', 'Longitude': -0.355943, 'Latitude': 51.815729}, '210021511560': {'CommonName': 'Bowers Way', 'Longitude': -0.356758, 'Latitude': 51.81887}, '210021500220': {'CommonName': 'Old Cock Inn', 'Longitude': -0.357252, 'Latitude': 51.817258}, '210021511570': {'CommonName': 'St Georges School', 'Longitude': -0.3549, 'Latitude': 51.821685}, '210021511580': {'CommonName': 'Ox Lane', 'Longitude': -0.355325, 'Latitude': 51.823148}, '210021500240': {'CommonName': 'Church Green Terminus', 'Longitude': -0.357653, 'Latitude': 51.81658}, '210021511590': {'CommonName': 'Dell Close', 'Longitude': -0.354482, 'Latitude': 51.826364}, '210021500200': {'CommonName': 'Bowers Way', 'Longitude': -0.356687, 'Latitude': 51.818806}, '210021500190': {'CommonName': 'St Georges School', 'Longitude': -0.354755, 'Latitude': 51.822061}, '210021511613': {'CommonName': 'Masefield Road', 'Longitude': -0.352746, 'Latitude': 51.827806}, '210021511615': {'CommonName': 'Beeching Close', 'Longitude': -0.349594, 'Latitude': 51.829488}, '210021511620': {'CommonName': 'The Red Cow PH', 'Longitude': -0.347604, 'Latitude': 51.830728}, '210021500185': {'CommonName': 'Ox Lane', 'Longitude': -0.35518, 'Latitude': 51.823155}, '210021500180': {'CommonName': 'Dell Close', 'Longitude': -0.353979, 'Latitude': 51.826636}, '210021501120': {'CommonName': 'Westfield Road', 'Longitude': -0.34667, 'Latitude': 51.830868}, '210021501130': {'CommonName': 'Porters Hill', 'Longitude': -0.343695, 'Latitude': 51.82731}, '210021500170': {'CommonName': 'Masefield Road', 'Longitude': -0.352618, 'Latitude': 51.827741}, '210021500120': {'CommonName': 'Beeching Close', 'Longitude': -0.349568, 'Latitude': 51.829407}, '210021500110': {'CommonName': 'The Red Cow PH', 'Longitude': -0.347626, 'Latitude': 51.830512}, '210021510620': {'CommonName': 'Westfield Road', 'Longitude': -0.346931, 'Latitude': 51.83088}, '210021510600': {'CommonName': 'Porters Hill', 'Longitude': -0.343577, 'Latitude': 51.826948}, '210021501150': {'CommonName': 'Lower Luton Road West', 'Longitude': -0.341151, 'Latitude': 51.825835}, '210021501170': {'CommonName': 'Roundfield Avenue', 'Longitude': -0.339162, 'Latitude': 51.827066}, '210021510480': {'CommonName': 'The Malta PH', 'Longitude': -0.341188, 'Latitude': 51.824838}, '210021510580': {'CommonName': 'Southview Road', 'Longitude': -0.339261, 'Latitude': 51.825539}, '210021501180': {'CommonName': 'Whitings Close', 'Longitude': -0.336847, 'Latitude': 51.828049}, '210021510570': {'CommonName': 'Roundfield Avenue', 'Longitude': -0.339104, 'Latitude': 51.826661}, '210021501200': {'CommonName': 'Holcroft Road', 'Longitude': -0.334276, 'Latitude': 51.826538}, '210021510560': {'CommonName': 'Whitings Close', 'Longitude': -0.336041, 'Latitude': 51.827867}, '210021510540': {'CommonName': 'Holcroft Road', 'Longitude': -0.334472, 'Latitude': 51.825948}, '210021501220': {'CommonName': 'Tallents Crescent', 'Longitude': -0.333314, 'Latitude': 51.82469}, '210021501290': {'CommonName': 'Lower Luton Road East', 'Longitude': -0.334573, 'Latitude': 51.822029}, '210021501300': {'CommonName': 'Common Lane', 'Longitude': -0.334337, 'Latitude': 51.821746}, '210021501320': {'CommonName': 'Valley Rise', 'Longitude': -0.325358, 'Latitude': 51.820486}, '210021510520': {'CommonName': 'Tallents Crescent', 'Longitude': -0.3339, 'Latitude': 51.824941}, '210021510500': {'CommonName': 'Lower Luton Road East', 'Longitude': -0.334611, 'Latitude': 51.822182}, '210021501340': {'CommonName': 'Castle Rise', 'Longitude': -0.321517, 'Latitude': 51.819604}, '210021501360': {'CommonName': 'Cherry Trees Restaurant', 'Longitude': -0.315346, 'Latitude': 51.818571}, '210021510440': {'CommonName': 'Valley Rise', 'Longitude': -0.325794, 'Latitude': 51.820474}, '210021501380': {'CommonName': 'Folly Fields', 'Longitude': -0.308865, 'Latitude': 51.81766}, '210021510420': {'CommonName': 'Castle Rise', 'Longitude': -0.321062, 'Latitude': 51.819355}, '210021501400': {'CommonName': 'Cottages', 'Longitude': -0.3031, 'Latitude': 51.815878}, '210021510400': {'CommonName': 'Cherry Trees Restaurant', 'Longitude': -0.315886, 'Latitude': 51.818462}, '210021501500': {'CommonName': "St Helen's Church", 'Longitude': -0.293672, 'Latitude': 51.812342}, '210021501510': {'CommonName': 'Memorial Hall', 'Longitude': -0.290307, 'Latitude': 51.81081}, '210021510380': {'CommonName': 'Folly Fields', 'Longitude': -0.309285, 'Latitude': 51.817693}, '210021510360': {'CommonName': 'Cottages', 'Longitude': -0.303625, 'Latitude': 51.815804}, '210021510340': {'CommonName': 'Rose Lane', 'Longitude': -0.2943, 'Latitude': 51.815319}, '210021501560': {'CommonName': 'Offas Way', 'Longitude': -0.288309, 'Latitude': 51.809549}, '210021501570': {'CommonName': 'Caesars Road', 'Longitude': -0.288586, 'Latitude': 51.808375}, '210021510260': {'CommonName': "St Helen's Church", 'Longitude': -0.293885, 'Latitude': 51.812093}, '210021501580': {'CommonName': 'Lamer Fields', 'Longitude': -0.288352, 'Latitude': 51.807274}, '210021510250': {'CommonName': 'Memorial Hall', 'Longitude': -0.291215, 'Latitude': 51.810958}, '210021501600': {'CommonName': 'Vale Court', 'Longitude': -0.290524, 'Latitude': 51.805831}, '210021510200': {'CommonName': 'Offas Way', 'Longitude': -0.288372, 'Latitude': 51.80981}, '210021501571': {'CommonName': 'Caesars Road', 'Longitude': -0.288659, 'Latitude': 51.808735}, '210021510180': {'CommonName': 'Lamer Fields', 'Longitude': -0.289004, 'Latitude': 51.807275}, '210021510160': {'CommonName': 'Vale Court', 'Longitude': -0.291379, 'Latitude': 51.80623}, '210021501660': {'CommonName': 'The Wicked Lady PH', 'Longitude': -0.296547, 'Latitude': 51.799966}, '210021510100': {'CommonName': 'The Wicked Lady PH', 'Longitude': -0.297024, 'Latitude': 51.799631}, '210021510080': {'CommonName': 'Langley Grove', 'Longitude': -0.303375, 'Latitude': 51.783816}, '210021501680': {'CommonName': 'Langley Grove', 'Longitude': -0.303098, 'Latitude': 51.783866}, '210021501700': {'CommonName': "St Leonard's Church", 'Longitude': -0.304639, 'Latitude': 51.781442}, '210021501720': {'CommonName': 'Village Hall', 'Longitude': -0.307286, 'Latitude': 51.778872}, '210021501740': {'CommonName': 'Reynolds Crescent', 'Longitude': -0.310092, 'Latitude': 51.776728}, '210021510060': {'CommonName': "St Leonard's Church", 'Longitude': -0.304593, 'Latitude': 51.781873}, '210021510040': {'CommonName': 'Village Hall', 'Longitude': -0.306857, 'Latitude': 51.779496}, '210021510020': {'CommonName': 'Reynolds Crescent', 'Longitude': -0.31052, 'Latitude': 51.776518}, '210021509980': {'CommonName': 'Sandringham Crescent', 'Longitude': -0.316285, 'Latitude': 51.772725}, '210021501780': {'CommonName': 'Sandringham Crescent', 'Longitude': -0.316025, 'Latitude': 51.772721}, '210021501910': {'CommonName': 'Sandringham School', 'Longitude': -0.307853, 'Latitude': 51.769933}, '210021501800': {'CommonName': 'Sandridge Gate Business Centre', 'Longitude': -0.318849, 'Latitude': 51.769642}, '210021502280': {'CommonName': 'Lancaster Road', 'Longitude': -0.323597, 'Latitude': 51.765123}, '210021509960': {'CommonName': 'Sandridge Gate Business Centre', 'Longitude': -0.318683, 'Latitude': 51.770224}, '210021509520': {'CommonName': 'Lancaster Road', 'Longitude': -0.323085, 'Latitude': 51.765629}, '210021502300': {'CommonName': 'Seymour Road', 'Longitude': -0.326358, 'Latitude': 51.762942}, '210021502320': {'CommonName': 'Boundary Road', 'Longitude': -0.329004, 'Latitude': 51.760767}, '210021509500': {'CommonName': 'Seymour Road', 'Longitude': -0.326083, 'Latitude': 51.763342}, '210021509480': {'CommonName': 'Boundary Road', 'Longitude': -0.329818, 'Latitude': 51.760311}, '210021509460': {'CommonName': 'Chime Square', 'Longitude': -0.33445, 'Latitude': 51.756897}, '210021502340': {'CommonName': 'Chime Square', 'Longitude': -0.334128, 'Latitude': 51.756973}, '210021503240': {'CommonName': "St Peter's Street", 'Longitude': -0.336955, 'Latitude': 51.753776}, '210021508500': {'CommonName': "St Peter's Street", 'Longitude': -0.337171, 'Latitude': 51.753833}, '210021505080': {'CommonName': 'Police Station', 'Longitude': -0.337889, 'Latitude': 51.752036}, '210021505100': {'CommonName': 'Lattimore Road', 'Longitude': -0.332162, 'Latitude': 51.750957}, '210021505170': {'CommonName': 'St Albans City Railway Station', 'Longitude': -0.326862, 'Latitude': 51.750504}, '210021504535': {'CommonName': 'Telford Court', 'Longitude': -0.330462, 'Latitude': 51.74873}, '210021506820': {'CommonName': 'Police Station', 'Longitude': -0.337203, 'Latitude': 51.751784}, '210021506800': {'CommonName': 'Lattimore Road', 'Longitude': -0.333493, 'Latitude': 51.751012}, '210021504560': {'CommonName': 'Alma Road', 'Longitude': -0.330791, 'Latitude': 51.747296}, '210021504580': {'CommonName': 'Grosvenor Road', 'Longitude': -0.327255, 'Latitude': 51.745366}, '210021506775': {'CommonName': 'Iceland', 'Longitude': -0.330365, 'Latitude': 51.750581}, '210021506795': {'CommonName': 'St Albans City Railway Station', 'Longitude': -0.32697, 'Latitude': 51.750316}, '210021504530': {'CommonName': 'Alexandra Road', 'Longitude': -0.329783, 'Latitude': 51.749862}, '210021504534': {'CommonName': 'Telford Court', 'Longitude': -0.331031, 'Latitude': 51.748234}, '210021504600': {'CommonName': 'Cunningham Avenue', 'Longitude': -0.323989, 'Latitude': 51.743575}, '210021507260': {'CommonName': 'Grosvenor Road', 'Longitude': -0.32858, 'Latitude': 51.74596}, '210021507240': {'CommonName': 'Cunningham Avenue', 'Longitude': -0.323596, 'Latitude': 51.743237}, '210021504620': {'CommonName': 'Mile House Lane', 'Longitude': -0.316204, 'Latitude': 51.73948}, '210021504640': {'CommonName': 'Drakes Drive', 'Longitude': -0.312469, 'Latitude': 51.737484}, '210021507220': {'CommonName': 'Mile House Lane', 'Longitude': -0.317861, 'Latitude': 51.740106}, '210021507200': {'CommonName': 'Drakes Drive', 'Longitude': -0.313147, 'Latitude': 51.737575}, '210021504680': {'CommonName': 'North Orbital Road', 'Longitude': -0.303789, 'Latitude': 51.732216}, '210021504700': {'CommonName': 'Leisure Centre', 'Longitude': -0.300857, 'Latitude': 51.728918}, '210021504780': {'CommonName': 'Kings Road', 'Longitude': -0.299028, 'Latitude': 51.726338}, '210021507180': {'CommonName': 'Birklands Park', 'Longitude': -0.308975, 'Latitude': 51.73488}, '210021507160': {'CommonName': 'North Orbital Road', 'Longitude': -0.304894, 'Latitude': 51.732483}, '210021504800': {'CommonName': 'Peters Avenue', 'Longitude': -0.301734, 'Latitude': 51.725226}, '210021504820': {'CommonName': 'Shenley Lane', 'Longitude': -0.305454, 'Latitude': 51.723697}, '210021507140': {'CommonName': 'Leisure Centre', 'Longitude': -0.301034, 'Latitude': 51.72884}, '210021507120': {'CommonName': 'Kings Road', 'Longitude': -0.298978, 'Latitude': 51.726895}, '210021504815': {'CommonName': 'Boyes Crescent', 'Longitude': -0.308116, 'Latitude': 51.723367}, '210021504850': {'CommonName': 'Telford Road', 'Longitude': -0.304075, 'Latitude': 51.721465}, '210021507060': {'CommonName': 'Peters Avenue', 'Longitude': -0.300716, 'Latitude': 51.725733}, '210021507050': {'CommonName': 'Shenley Lane', 'Longitude': -0.305935, 'Latitude': 51.723605}, '210021504860': {'CommonName': 'Walsingham Way', 'Longitude': -0.302275, 'Latitude': 51.719659}, '210021504880': {'CommonName': 'Caledon Road', 'Longitude': -0.296784, 'Latitude': 51.719759}, '210021504805': {'CommonName': 'Boyes Crescent', 'Longitude': -0.30911, 'Latitude': 51.723498}, '210021504825': {'CommonName': 'The Chapel', 'Longitude': -0.311706, 'Latitude': 51.722987}, '210021504890': {'CommonName': 'High Street', 'Longitude': -0.293124, 'Latitude': 51.720839}, '210021504845': {'CommonName': 'Beningfield Drive', 'Longitude': -0.315087, 'Latitude': 51.72201}, '210021504835': {'CommonName': 'The Clock Tower', 'Longitude': -0.314024, 'Latitude': 51.722175}, '210021507040': {'CommonName': 'Telford Road', 'Longitude': -0.304794, 'Latitude': 51.721988}, '210021507020': {'CommonName': 'Walsingham Way', 'Longitude': -0.300932, 'Latitude': 51.71803}, '210021504955': {'CommonName': 'Caledon Road', 'Longitude': -0.296656, 'Latitude': 51.719704}, '210021504950': {'CommonName': 'High Street', 'Longitude': -0.293261, 'Latitude': 51.720662}, '210021507000': {'CommonName': 'Willowside', 'Longitude': -0.287186, 'Latitude': 51.718964}, '210021504900': {'CommonName': 'Willowside', 'Longitude': -0.288042, 'Latitude': 51.719291}, '210021504920': {'CommonName': 'Thamesdale', 'Longitude': -0.285251, 'Latitude': 51.718441}, '210021506970': {'CommonName': 'Thamesdale', 'Longitude': -0.285499, 'Latitude': 51.718408}, '210021504965': {'CommonName': 'Colney Fields Retail Park', 'Longitude': -0.286108, 'Latitude': 51.716844}, '210021504940': {'CommonName': 'The Bell Roundabout', 'Longitude': -0.280529, 'Latitude': 51.717365}, '210021001348': {'CommonName': 'Bell Lane', 'Longitude': -0.276757, 'Latitude': 51.716428}, '210021506960': {'CommonName': 'The Bell Roundabout', 'Longitude': -0.280536, 'Latitude': 51.717176}, '210021007300': {'CommonName': 'Bell Lane Cottages', 'Longitude': -0.286088, 'Latitude': 51.712374}, '210021005060': {'CommonName': 'Shenleybury Lane', 'Longitude': -0.293763, 'Latitude': 51.70808}, '210021001346': {'CommonName': 'Bell Lane', 'Longitude': -0.276725, 'Latitude': 51.715762}, '210021007260': {'CommonName': 'Bell Lane Cottages', 'Longitude': -0.285542, 'Latitude': 51.712654}, '210021006840': {'CommonName': 'Shenleybury Lane', 'Longitude': -0.294383, 'Latitude': 51.70853}, '210021007310': {'CommonName': 'Shenleybury Cottages', 'Longitude': -0.289296, 'Latitude': 51.702529}, '210021007250': {'CommonName': 'Shenleybury Cottages', 'Longitude': -0.289915, 'Latitude': 51.703006}, '210021007240': {'CommonName': 'Porters Park Drive', 'Longitude': -0.288306, 'Latitude': 51.699224}, '210021007265': {'CommonName': 'Nell Gwynn Close', 'Longitude': -0.288578, 'Latitude': 51.697789}, '210021007270': {'CommonName': 'Cockle Way', 'Longitude': -0.291771, 'Latitude': 51.695605}, '210021007275': {'CommonName': 'Fielders Way', 'Longitude': -0.291788, 'Latitude': 51.693214}, '210021007410': {'CommonName': 'Shenley Park', 'Longitude': -0.282593, 'Latitude': 51.693808}, '210021007340': {'CommonName': 'King William IV PH', 'Longitude': -0.280914, 'Latitude': 51.691517}, '210021007325': {'CommonName': 'Cockle Way', 'Longitude': -0.292351, 'Latitude': 51.695569}, '210021007350': {'CommonName': 'White Horse PH', 'Longitude': -0.277796, 'Latitude': 51.688288}, '210021007345': {'CommonName': 'Fielders Way', 'Longitude': -0.290418, 'Latitude': 51.6935}, '210021007355': {'CommonName': 'Andrew Close', 'Longitude': -0.285958, 'Latitude': 51.693956}, '210021007230': {'CommonName': 'Shenley Park', 'Longitude': -0.283404, 'Latitude': 51.693784}, '210021007220': {'CommonName': 'King William IV PH', 'Longitude': -0.280969, 'Latitude': 51.691221}, '210021007210': {'CommonName': 'White Horse PH', 'Longitude': -0.278565, 'Latitude': 51.688614}, '210021002590': {'CommonName': 'The White House', 'Longitude': -0.276539, 'Latitude': 51.6814}, '210021004110': {'CommonName': 'The White House', 'Longitude': -0.276798, 'Latitude': 51.681044}, '210021004105': {'CommonName': 'Stapleton Road', 'Longitude': -0.274518, 'Latitude': 51.676334}, '210021002600': {'CommonName': 'Stapleton Road', 'Longitude': -0.27415, 'Latitude': 51.676131}, '210021002790': {'CommonName': 'Stanborough Avenue', 'Longitude': -0.275689, 'Latitude': 51.674841}, '210021002795': {'CommonName': 'Ayot Path', 'Longitude': -0.277659, 'Latitude': 51.673215}, '210021002800': {'CommonName': 'Stilton Path', 'Longitude': -0.278194, 'Latitude': 51.672099}, '210021002815': {'CommonName': 'Greenside', 'Longitude': -0.279119, 'Latitude': 51.670206}, '210021002820': {'CommonName': 'Torworth Road', 'Longitude': -0.282428, 'Latitude': 51.668744}, '210021002825': {'CommonName': 'Leeming Road', 'Longitude': -0.282023, 'Latitude': 51.666841}, '210021003820': {'CommonName': 'Warenford Way', 'Longitude': -0.280557, 'Latitude': 51.665443}, '210021003997': {'CommonName': 'Stanborough Avenue', 'Longitude': -0.274965, 'Latitude': 51.675244}, '210021003996': {'CommonName': 'Ayot Path', 'Longitude': -0.277618, 'Latitude': 51.673547}, '210021003840': {'CommonName': 'Aberford Road', 'Longitude': -0.275394, 'Latitude': 51.662805}, '210021003995': {'CommonName': 'Stilton Path', 'Longitude': -0.278571, 'Latitude': 51.671682}, '210021003992': {'CommonName': 'Greenside', 'Longitude': -0.278998, 'Latitude': 51.670348}, '210021003990': {'CommonName': 'Torworth Road', 'Longitude': -0.282056, 'Latitude': 51.669008}, '210021003620': {'CommonName': 'Leeming Road', 'Longitude': -0.282181, 'Latitude': 51.666879}, '210021002955': {'CommonName': 'Warenford Way', 'Longitude': -0.280646, 'Latitude': 51.665409}, '210021002950': {'CommonName': 'Aberford Road', 'Longitude': -0.276005, 'Latitude': 51.663084}, '210021003040': {'CommonName': 'Fountain Court', 'Longitude': -0.274558, 'Latitude': 51.662739}, '210021002945': {'CommonName': "St Teresa's School", 'Longitude': -0.272021, 'Latitude': 51.660264}, '210021003050': {'CommonName': 'Caishowe Road', 'Longitude': -0.271848, 'Latitude': 51.664425}, '210021003060': {'CommonName': 'Delamere Road', 'Longitude': -0.269456, 'Latitude': 51.665703}, '210021004140': {'CommonName': 'Elstree Studios', 'Longitude': -0.270783, 'Latitude': 51.658214}, '210021002640': {'CommonName': 'Hertswood School', 'Longitude': -0.266201, 'Latitude': 51.665745}, '210021004070': {'CommonName': 'Hertswood School', 'Longitude': -0.266574, 'Latitude': 51.665831}, '210021002650': {'CommonName': 'Thrift Farm Lane', 'Longitude': -0.265979, 'Latitude': 51.66361}, '210021002667': {'CommonName': 'Tesco', 'Longitude': -0.270415, 'Latitude': 51.657255}, '210021002660': {'CommonName': 'Meadow Road', 'Longitude': -0.268056, 'Latitude': 51.661087}, '210021003790': {'CommonName': "St Teresa's School", 'Longitude': -0.27204, 'Latitude': 51.660507}, '210021002670': {'CommonName': 'Elstree Studios', 'Longitude': -0.270158, 'Latitude': 51.658313}, '210021002680': {'CommonName': 'Furzehill Road', 'Longitude': -0.276353, 'Latitude': 51.655454}, '210021004120': {'CommonName': 'Furzehill Road', 'Longitude': -0.275285, 'Latitude': 51.656158}, '210021004720': {'CommonName': 'Summerswood Primary School', 'Longitude': -0.268675, 'Latitude': 51.650188}, '210021002690': {'CommonName': 'Glenhaven Avenue', 'Longitude': -0.278477, 'Latitude': 51.654352}, '210021004770': {'CommonName': 'Cranes Way', 'Longitude': -0.265002, 'Latitude': 51.648327}, '210021003000': {'CommonName': 'Baptist Church', 'Longitude': -0.276014, 'Latitude': 51.654496}, '210021004235': {'CommonName': 'Elstree & Borehamwood Railway Station', 'Longitude': -0.27937, 'Latitude': 51.653286}, '210021002090': {'CommonName': 'Oakwood Avenue', 'Longitude': -0.271387, 'Latitude': 51.65146}, '210021002060': {'CommonName': 'Summerswood Primary School', 'Longitude': -0.269161, 'Latitude': 51.650321}, '210021004680': {'CommonName': 'Oak Farm', 'Longitude': -0.265396, 'Latitude': 51.650131}, '210021002350': {'CommonName': 'Ripon Park', 'Longitude': -0.26112, 'Latitude': 51.650805}, '210021004670': {'CommonName': 'Thornbury Gardens', 'Longitude': -0.261601, 'Latitude': 51.651073}, '210021004250': {'CommonName': 'Elstree & Borehamwood Railway Station', 'Longitude': -0.279686, 'Latitude': 51.653345}}, 'remarks': None}

    handler = ServiceTagger(vehicle_locations=vehicle_location,
                            timetable=timetable)
    vehicles = handler.tag_buses()
    print(vehicles['remarks'])
    print(vehicles['response'])
    print('-'*30)

    for vehicle in vehicles['response']:
        print('VEHICLE DETAILS')
        for key, value in vehicle.items():
            print(' '*5+'{:22}: {}'.format(key, value))
        print('-' * 30)
