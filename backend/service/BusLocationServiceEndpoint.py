import re

from api_endpoints.Bus_Live_Location_Service import BusLocationFetcher, VehicleInfoFetcher

class BusLocationServiceEndpoint:

    @staticmethod
    def get_bus_location_without_tagging(line_ref: str, noc: str):
        api_client = BusLocationFetcher.BusLocationFetcher()
        results = api_client.get_bus_locations(operator_noc=noc, line_ref=line_ref)
        labelled_results = BusLocationServiceEndpoint._label_vehicle_with_info(vehicle_list=results, attributes=['make', 'colour'])
        return labelled_results

    @staticmethod
    def get_bus_location_by_bounding_box(min_lat: float, max_lat: float, min_lon: float, max_lon: float):
        api_client = BusLocationFetcher.BusLocationFetcher()
        results = api_client.get_bus_locations(bounding_box=f'{min_lon},{min_lat},{max_lon},{max_lat}')
        return results

    @staticmethod
    def _label_vehicle_with_info(vehicle_list: list, attributes: list) -> list:
        """
        Fetches vehicle information from the DVLA API and adds it to the vehicle dictionary.

        :param vehicle_list: dictionary containing vehicle reference code as key and 'latitude', 'longitude', 'bearing', 'speed' as values
        :param attributes: list of attributes to fetch from the DVLA API

        :return: dictionary containing vehicle reference code as key and 'latitude', 'longitude', 'bearing', 'speed' and the specified attributes as values
        """
        out_vehicle_list = []
        PLACEHOLDER_FOR_MISSING_ATTRIBUTES = None

        for vehicle in vehicle_list:
            vehicle_dict = {attribute: PLACEHOLDER_FOR_MISSING_ATTRIBUTES for attribute in attributes}
            reg_code = vehicle.get('vehicle_unique_id') or ''
            reg_code = ''.join([char for char in reg_code if char != ' '])

            # use regex to match current-format UK vehicle registration numbers (e.g., AB12CDE)
            if re.match(r'^[A-Z]{2}\d{2}[A-Z]{3}$', reg_code):
                vehicle_dict = VehicleInfoFetcher.VehicleInfoFetcher().fetch_vehicle_info(vehicle_registration=reg_code, extract_attributes=attributes)

            out_vehicle_list.append(vehicle | vehicle_dict)

        return out_vehicle_list



# Matches UK number plates: prefix (A123 BCD), suffix (ABC 123D) and current (AB12 CDE) formats
UK_NUMBER_PLATE_PATTERN = re.compile(
    r'^([A-Z]{3}\s?(\d{3}|\d{2}|\d{1})\s?[A-Z])|([A-Z]\s?(\d{3}|\d{2}|\d{1})\s?[A-Z]{3})|'
    r'(([A-HK-PRSVWY][A-HJ-PR-Y])\s?([0][2-9]|[1-9][0-9])\s?[A-HJ-PR-Z]{3})$'
)


class OutputDictionaryTransformer:
    """

    Returns schema like so

{
  "status": "Success" or "Failure" (String),
  "remarks": None or "Tagging Failed" (optional) (String),
  "content": {
    "closest_stops": [
      {
        "stop_id": _string_,
        "stopName": _string_,
        "stopLatitude": _double_,
        "stopLongitude": _double_
      },
      ...
      {
        "stop_id": _string_,
        "stopName": _string_,
        "stopLatitude": _double_,
        "stopLongitude": _double_
      }
    ],
    "timetables":
      {
        "direction": _string_,
        "services": [ (can be an empty list if timetable can't be found for that direction)
          {
            "serviceOffset": _int_,
            "serviceArrivalTime": _string_,
            "serviceStops": [
              {
                "sequence": _int_,
                "arrival_time": _string_,
                "stop_point_id": _string_,
                "majorStop": _bool_
              },
              {
                "sequence": _int_,
                "arrival_time": _string_,
                "stop_point_id": _string_,
                "majorStop": _bool_
              }
            ]
          },
          ...,
          {
            "serviceOffset": _int_,
            "serviceArrivalTime": _string_,
            "serviceStops": [
              {
                "sequence": _int_,
                "arrival_time": _string_,
                "stopPointId": _string_,
                "majorStop": _bool_
              },
              {
                "sequence": _int_,
                "arrival_time": _string_,
                "stopPointId": _string_,
                "majorStop": _bool_
              }
            ]
          }
        ]
      },
      {
        "direction": _string_,
        "services": [ (can be empty list if there are no services running this direction)
          {
            "service_offset": _int_,
            "service_arrival_time": _string_,
            "service_operator_name": _string_,
            "service_stops": [
              {
                "sequence": _int_,
                "arrival_time": _string_,
                "stop_point_id": _string_,
                "major_stop": _bool_
              },
              ...,
              {
              "sequence": _int_,
                "arrival_time": _string_,
                "stop_point_id": _string_,
                "major_stop": _bool_
              }
            ]
          },
          {
            "service_offset": _int_,
            "service_arrival_time": _string_,
            "service_operator_name": _string_,
            "service_stops": [
              {
                 "sequence": _int_,
                "arrival_time": _string_,
                "stop_point_id": _string_,
                "major_stop": _bool_
              },
              {
                 "sequence": _int_,
                "arrival_time": _string_,
                "stop_point_id": _string_,
                "major_stop": _bool_
              }
            ]
          }
        ]
      }
    ],
    "vehicle_locations": { (can be empty if no vehicle location is found)
      "direction": _string_,
      "vehicles": [
        {
          "destination_name": _string_,
          "destination_id": _string_,
          "origin_name": _string_,
          "origin_id": _string_,
          "latitude": _double_,
          "longitude": _double_,
          "make": _string_ (optional),
          "color": _string_ (optional),
          "nearest_stops": [
            {
              "stop_name": _string_,
              "stop_latitude": _double_,
              "stop_longitude": _double_,
              "stop_id": _string_
            }
          ] (optional),
          "status": _string_ (optional),
          "time_difference": _int_ (optional),
          "recorded_minutes_ago": _int_,
          "vehicle_unique_id": _string_,
          "is_unique_id_number_plate": _bool_
        }
      ]
    },
    "bus_stops": [
      {
        "stop_id": _string_,
        "stop_name": _string_,
        "stop_latitude": _double_,
        "stop_longitude": _double_
      },
      {
        "stop_id": _string_,
        "stop_name": _string_,
        "stop_latitude": _double_,
        "stop_longitude": _double_
      }
    ]
  }
}
    """

    def __init__(self, input_dict):
        self.input_dict = input_dict
        self.vehicle_locations = input_dict["vehicle_location"]
        self.timetable_for_all_directions = input_dict['timetable']
        self.output_dict = {}
        self.tagging_success = True
        self.timetable_fetching_success = True
        self.vehicle_location_success = True


    def transform(self):
        self._get_closest_stop()
        self._get_vehicle_location()
        self._get_timetable()
        self._get_bus_stops()

        remarks = ''
        status = 'Failure'

        if not self.timetable_fetching_success: remarks += ' timetable fetching failed,'
        if not self.vehicle_location_success: remarks += ' vehicle location fetching failed,'
        if not self.tagging_success: remarks += ' tagging failed,'

        if set(value == [] for value in list(self.output_dict.values())) == {True}:
            remarks = 'The supplied Atco-code, Operator-noc and Line-ref do not match any known bus service,'

        if self.timetable_fetching_success and self.vehicle_location_success and self.tagging_success: status = 'success'

        return {
            'status': 'Success' if remarks == '' else status,
            'remarks': None if remarks == '' else remarks.rstrip(',').lstrip(' ').title(),
            'content': self.output_dict
        }

    def _get_closest_stop(self):
        output_list = []
        for key, value in self.timetable_for_all_directions['closest_stops'].items():
            output_list.append({'stop_id': key,
                                'stop_name': value['CommonName'],
                                'stop_latitude': value['Latitude'],
                                'stop_longitude': value['Longitude']})
        self.output_dict['closest_stops'] = output_list

    def _get_vehicle_location(self):
        direction_list = []
        self.output_dict['vehicle_locations'] = []

        if self.vehicle_locations == []:
            self.vehicle_location_success = False
            return

        for vehicle in self.vehicle_locations:
            vehicle_id = self._get_tag_value_or_default(vehicle, 'vehicle_unique_id')
            vehicle_dict = {'destination_name': self._get_tag_value_or_default(vehicle, 'destination_name'),
                            'destination_id': self._get_tag_value_or_default(vehicle, 'destination_ref'),
                            'latitude': self._get_tag_value_or_default(vehicle, 'latitude'),
                            'longitude': self._get_tag_value_or_default(vehicle, 'longitude'),
                            'status': self._get_tag_value_or_default(vehicle, 'status'),
                            'time_difference': self._get_tag_value_or_default(vehicle, 'time_difference'),
                            'service_offset': self._get_tag_value_or_default(vehicle, 'offsets'),
                            'recorded_minutes_ago': self._get_tag_value_or_default(vehicle, 'recorded_minutes_ago'),
                            'vehicle_unique_id': vehicle_id,
                            'is_unique_id_number_plate': bool(vehicle_id) and bool(UK_NUMBER_PLATE_PATTERN.match(vehicle_id)),
                            'color': self._get_tag_value_or_default(vehicle, 'colour'),
                            'make': self._get_tag_value_or_default(vehicle, 'make')}

            try:
                nearest_stops = []
                for i, stop in enumerate(vehicle['nearest_stops']):
                    nearest_stops.append({'stop_name': stop['CommonName'], 'stop_latitude': stop['Latitude'],
                                          'stop_longitude': stop['Longitude'],
                                          'stop_id': vehicle['route_link'][i]})
                vehicle_dict['nearest_stops'] = nearest_stops

            except KeyError:
                vehicle_dict['nearest_stops'] = []

            if vehicle['direction_ref'] not in direction_list:
                direction_list.append(vehicle['direction_ref'])
                self.output_dict['vehicle_locations'].append({'direction': vehicle['direction_ref'], 'vehicles': [vehicle_dict]})

            else:
                for dictionary in self.output_dict['vehicle_locations']:
                    if dictionary['direction'] == vehicle['direction_ref']:
                        dictionary['vehicles'].append(vehicle_dict)
                        break


    def _get_timetable(self):

        self.output_dict['timetables'] = []

        for direction in self.timetable_for_all_directions['timetables']:

            direction_dict = {'direction': direction, 'services': []}

            if self.timetable_for_all_directions['timetables'][direction] == []: self.timetable_fetching_success = False

            for service in self.timetable_for_all_directions['timetables'][direction]:

                service_dict = {'service_offset': self._get_tag_value_or_default(service, 'offsets'),
                                'service_arrival_time': self._get_tag_value_or_default(service, 'arrival_time'),
                                'service_stops': [],
                                'service_operator_name': list(service['operator_info'].values())[0]['OperatorShortName']}
                for i, stop in enumerate(service['stop_points']):
                    try:
                        service_dict['service_stops'].append(
                            {'sequence': i, 'arrival_time': service['arrival_times_vector'][i],
                             'stop_point_id': stop, 'major_stop': service['major_stops'][i]})
                    except IndexError: pass  # arrival/major-stop vectors can be shorter than the stop list
                direction_dict['services'].append(service_dict)
            self.output_dict['timetables'].append(direction_dict)

    def _get_tag_value_or_default(self, dict, tag, default=None):

        try:
            return dict[tag]
        except KeyError:
            if tag in ['time_difference']: self.tagging_success = False
            return default

    def _get_bus_stops(self):

        stop_points_dict = self.timetable_for_all_directions['stop_points']
        bus_stop_list = []

        for key, value in stop_points_dict.items():
            bus_stop_list.append({'stop_id': key, 'stop_name': value['CommonName'], 'stop_latitude': value['Latitude'],
                                  'stop_longitude': value['Longitude']})

        self.output_dict['bus_stops'] = bus_stop_list

if __name__ == "__main__":
    print(BusLocationServiceEndpoint.get_bus_location_without_tagging(line_ref='626', noc='SULV'))
    # OutputDictionaryTransformer can be exercised with a full timetable dictionary (500+ lines, omitted here):
    # OutputDictionaryTransformer(input_dict={'timetable': ..., 'vehicle_location': [...]}).transform()
