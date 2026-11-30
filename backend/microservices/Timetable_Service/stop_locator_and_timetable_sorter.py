import utils.LocationKDTree
from microservices.Timetable_Service import timetable_parser
import numpy as np
from datetime import datetime
from typing import List, Tuple


class StopLocatorAndTimetableSorter:
    """
    Class takes in a dictionary of stop points and timetables, as well as a user coordinate and time of request.
    Class processes the timetables and returns them with each labelled by a certain offset based on the current time and the closest stop to the user coordinate.
    """

    def __init__(self, stop_points_dict: dict, timetables_dict: dict) -> None:
        """
        Initializes timetable dictionary and stop_points_dictionaries.
        Uses stop_points_dict to construct a KDTree for efficient nearest neighbor search later on.
        Note we don't call _find_closest_stop_group here as we may want to search around other coordinates around the same KD Tree.

        :param stop_points_dict: dictionary of all stop points, e.g., {PF0001121:043: {'CommonName': 'Stop Name', 'Latitude': 51.123, 'Longitude': -0.123}...}
        :param timetables_dict: dictionary of all timetables for all directions
        """
        self.stop_points_dict = stop_points_dict
        self.timetables_dict = timetables_dict

        self.stop_coordinates = [(v['Latitude'], v['Longitude']) for v in stop_points_dict.values()]
        self.tree = utils.LocationKDTree.KDTree(self.stop_coordinates)

    def _find_closest_stop_cluster(self, user_coordinate: Tuple[float, float]) -> List[int]:
        """
        Find indices of the closest group of stops around the given user coordinate.

        :param user_coordinate: A tuple representing the user's coordinates (latitude, longitude).
        :return: A list of indices representing the closest group of stops.
        """
        num_stops = 3
        max_stops = 5 # maximum number of stops to prevent infinite loop
        cluster_tolerance = 0.001  # specifying how close the stops need to be considered a cluster

        while num_stops <= max_stops:  # keep increasing the number of stops until the cluster is found or max_stops is reached
            result = self.tree.query(user_coordinate, k=num_stops)
            distances, indices = result['distances'], result['indices']
            if abs(distances[0] - distances[-1]) > cluster_tolerance:
                return indices[:-1]  # this excludes the last element (which is just outside the tolerance level)
            num_stops += 1

        return indices

    def _get_closest_stop_group_info(self, user_coordinate: Tuple[float, float]) -> dict:
        """
        Find the coordinates of the closest group of stops around the given user coordinate.

        :param user_coordinate: A tuple representing the user's coordinates (latitude, longitude).
        :return: A dictionary with stop IDs as keys and stop information as values.
        """

        if not user_coordinate:
            print(f'User Coordinate {user_coordinate} is not a valid coordinate.')
            return {}
        if not all(isinstance(coord, (int, float)) for coord in user_coordinate):
            print(f'User Coordinate {user_coordinate} is not a valid coordinate.')
            return {}

        closest_stop_id_list = self._find_closest_stop_cluster(user_coordinate=user_coordinate)
        closest_stop_coordinates = [self.stop_coordinates[i] for i in closest_stop_id_list]

        output_info_dict = {
            stop_id: stop_info
            for stop_id, stop_info in self.stop_points_dict.items()
            if any(np.array_equal((stop_info['Latitude'], stop_info['Longitude']), coord) for coord in
                   closest_stop_coordinates)
        }

        return output_info_dict

    def __sort_timetables_by_arrival(self, timetables: list) -> list:
        """

        Sort timetables by their arrival time at the closest stop

        :param timetables: list of dictionary of timetables with the arrival_time at the closest stop under the key 'arrival_time'
        :return: list of dictionary of timetables sorted by arrival time at the closest stop
        """
        # Sort the timetables by their arrival time at the particular stop
        return sorted(timetables, key=lambda x: x['arrival_time'])

    def _label_timetables_with_offset(self, sorted_timetables: list, current_time: datetime) -> list:
        """

        Label each timetable with an offsets based on the current time
        > Timetables for services that has already passed are labeled with negative offsets
        > Timetable for services that are yet to arrive are labeled with positive offsets
        > The next immediate service is labeled with offset = 0

        :param sorted_timetables: list of dictionary of timetables sorted by arrival time at the closest stop
                e.g., [{'arrival_time': datetime object, 'arrival_times_vector': [str, str...], 'stop_points': [str, str...], 'major_stops': [bool, bool...], 'operator_info': str}...]
        :param current_time: the time at which the offset is determined from
        :return: a list of dictionary of timetables labeled with offsets
        """
        # Label each timetable with an offsets based on the current time

        offsets = [None for _ in range(len(sorted_timetables))]  # initialize array of offsets with None values
        labeled_timetables = []  # dictionaries will be appended here after labeling
        current_time_only = current_time.time()  # Extract the time element

        # Find the first arrival time that is in the future and label it 0
        future_found = False  # Flag to indicate if a future timetable has been found
        for i, timetable in enumerate(sorted_timetables):
            arrival_time = timetable['arrival_time']  # get the time at which the bus arrives at that closest stop
            arrival_time_only = arrival_time.time()  # Extract the time element

            if arrival_time_only >= current_time_only and not future_found:  # the first future timetable
                offsets[i] = 0
                future_found = True
            elif future_found:  # all future timetables -> labelled with increasingly greater offsets
                offsets[i] = offsets[i - 1] + 1
            else:  # start labelling the first with -1, then the next with -2... so the negative offsets are inverted
                offsets[i] = -1 if i == 0 else offsets[i - 1] - 1

        offsets = self.__invert_negative_elements(offsets)  # invert the negative offsets

        # Apply the offsets and convert arrival times to string format
        for i, timetable in enumerate(sorted_timetables):
            timetable['arrival_time'] = timetable['arrival_time'].strftime('%H:%M')
            timetable['offsets'] = offsets[i]
            labeled_timetables.append(timetable)

        return labeled_timetables

    def __invert_negative_elements(self, list_to_invert: list) -> list:

        """

        Inverts all the negative elements in a list of numbers

        :param list_to_invert: a list with both positive or negative elements
        :return: the equivalent list with the negative elements in reverse order
        """
        if list_to_invert != []:
            negative_component = [element for element in list_to_invert if element < 0]
            positive_component = [element for element in list_to_invert if element >= 0]
            list_to_invert = [negative_component[i] for i in
                              range(len(negative_component) - 1, -1, -1)] + positive_component

        return list_to_invert

    def _find_arrival_times_at_closest_stop(self, timetables, closest_stop_ref_code_list):
        """
        Find the arrival times at the closest stop for the given timetables

        :param timetables: List of timetables.
        :param closest_stop_ref_code_list: List of closest stop reference codes.
        :return: List of dictionaries with arrival times and timetable details.
        """
        time_of_arrival_at_closest_stop = []

        for timetable in timetables:
            arrival_times = timetable['arrival_times_vector']
            stop_points = timetable['stop_points']
            major_stops = timetable['major_stops']
            operator_info = timetable['operator_info']

            # Find the index of the stop point reference code in the closest stop reference code list
            found = False
            for stop_point_ref_code in closest_stop_ref_code_list:
                if stop_point_ref_code in stop_points:
                    arrival_time_index = stop_points.index(stop_point_ref_code)
                    arrival_time_at_closest_stop = arrival_times[arrival_time_index]
                    time_of_arrival_at_closest_stop.append({
                        'arrival_time': datetime.strptime(arrival_time_at_closest_stop, '%H:%M'),
                        'arrival_times_vector': arrival_times,
                        'stop_points': stop_points,
                        'major_stops': major_stops,
                        'operator_info': operator_info
                    })
                    found = True
                    break

            if not found:
                pass  # The timetable does not have the closest stop in its stop points

        return time_of_arrival_at_closest_stop

    def _process_direction_timetables(self, timetables, closest_stop_ref_code_list, current_time):
        """
        Process timetables for a single direction

        :param timetables: List of timetables for the direction
        :param closest_stop_ref_code_list: List of closest stop reference codes/ atco codes
        :param current_time:  current time to determine the offsets
        :return: List of processed timetables for the direction
        """
        time_of_arrival_at_closest_stop = self._find_arrival_times_at_closest_stop(timetables,
                                                                                   closest_stop_ref_code_list)
        sorted_timetables = self.__sort_timetables_by_arrival(time_of_arrival_at_closest_stop)
        labeled_timetables = self._label_timetables_with_offset(sorted_timetables, current_time)
        return labeled_timetables

    def process_timetables(self, user_coordinate: tuple, current_time: datetime) -> dict:
        """
        Process timetables to find the closest stops and label them with offsets based on the current time for each direction

        :param user_coordinate: tuple representing the user's coordinates (latitude, longitude)
        :param current_time: urrent time to determine the offsets, datetime object
        :return: dictionary of processed timetables for each direction
        """
        closest_stops_info = self._get_closest_stop_group_info(user_coordinate=user_coordinate)
        closest_stop_ref_code_list = list(closest_stops_info.keys())  # a list of the atco code of all the closest stops
        processed_timetables = {}

        # Process timetables seperately for each direction
        for direction, timetables in self.timetables_dict.items():
            processed_timetables[direction] = self._process_direction_timetables(
                timetables=timetables,
                closest_stop_ref_code_list=closest_stop_ref_code_list,
                current_time=current_time
            )

        return processed_timetables

    def get_stop_points_dict(self):
        return self.stop_points_dict


if __name__ == '__main__':

    # test code for sorting timetables 3.14
    normal_user_coordinate = (51.735461, -0.313465)
    current_time = datetime.now()

    file_1 = 'UNIB_602_UNIBPF000144918602_20210926_-_3c26fe25-e46b-4bd2-87f6-ded9475c882b.xml'
    file_2 = 'UNIB_602_UNIBPF000144918602_20220828_-_78db9bb8-f550-4a55-a8e0-eeddd4e2a6f2.xml'
    file_3 = 'UNIB_602_UNIBPF000144918602_20240204_-_a7d61b20-dfba-4d12-96d8-d5988738df9b.xml'

    handler = timetable_parser.TimetableGenerator(timetable_files_list=[file_1, file_2, file_3],
                                                  date=current_time)
    timetables_dict, stop_points_dict = handler.process_timetables()
    locator = StopLocatorAndTimetableSorter(stop_points_dict=stop_points_dict,
                                            timetables_dict=timetables_dict)
    processed_timetables = locator.process_timetables(user_coordinate=normal_user_coordinate,
                                                      current_time=current_time)
    print('--------------------------------------------')
    print(str(processed_timetables)[0:150]+'...')
    for direction, direction_timetables in processed_timetables.items():
        print('\n------------ Direction:', direction, '------------')
        print('       --- Current time: ', current_time.strftime('%H:%M'), '---     ')
        for timetable in direction_timetables:
            if timetable['offsets'] not in range(-4,4): pass
            else:
                print('Arrival time {:8}    ----    Offset {:3}'.format(
                    timetable['arrival_time'], timetable['offsets']))



    # additional test code for sorting timetables 3.14
    file_1 = 'SULV_84_SULVPF00024312101006884_20220402_-_6ef3d4d3-4ec1-4e24-b330-fd98245c9d94.xml'
    file_2 = 'SULV_84_SULVPF00024312101006884_20220828_-_885f0062-9224-4d1a-95ec-3c6beff958c5.xml'
    file_3 = 'SULV_84_SULVPF00024312101006884_20220828_-_b197246a-e32a-4a06-b328-c22c17a59d67.xml'
    file_4 = 'SULV_84_SULVPF00024312101006884_20240601_-_cd797b1e-4e43-44e3-a0ec-de428050aea4.xml'

    handler = timetable_parser.TimetableGenerator(timetable_files_list=[file_1, file_2, file_3, file_4], date=current_time)
    timetables_dict, stop_points_dict = handler.process_timetables()


    # test code for getting clusters 3.15
    normal_user_coordinate = (51.735461, -0.313465)
    invalid_user_coordinate_none = (None, None)
    invalid_user_coordinate_empty = ()

    current_time = datetime.now()

    file_1 = 'UNIB_602_UNIBPF000144918602_20210926_-_3c26fe25-e46b-4bd2-87f6-ded9475c882b.xml'
    file_2 = 'UNIB_602_UNIBPF000144918602_20220828_-_78db9bb8-f550-4a55-a8e0-eeddd4e2a6f2.xml'
    file_3 = 'UNIB_602_UNIBPF000144918602_20240204_-_a7d61b20-dfba-4d12-96d8-d5988738df9b.xml'

    handler = timetable_parser.TimetableGenerator(timetable_files_list=[file_1, file_2, file_3],
                                                  date=current_time)
    timetables_dict, stop_points_dict = handler.process_timetables()
    locator = StopLocatorAndTimetableSorter(stop_points_dict=stop_points_dict,
                                            timetables_dict=timetables_dict)
    normal_closest_stops = locator._get_closest_stop_group_info(user_coordinate=
                                                        normal_user_coordinate)
    invalid_closest_stops_none = locator._get_closest_stop_group_info(user_coordinate=
                                                        invalid_user_coordinate_none)
    invalid_closest_stops_empty = locator._get_closest_stop_group_info(user_coordinate=
                                                        invalid_user_coordinate_empty)

    print('\n------------ Nearest Stop Cluster ------------')
    print(normal_closest_stops)

    print('\n----------- Erroneous Stop Cluster ------------')
    print(invalid_closest_stops_none)
    print(invalid_closest_stops_empty)
