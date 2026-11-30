# Logic --> TimetableParser creates common dictionary that all services_dict in the file share
# ... then for each service, we group them in terms of operational profile
# ... then we create a timetable object for all services_dict with the operational profile
# ... within the timetable object, we aggregate the resulting timetable vectors
from datetime import datetime, timedelta
from determination.Timetable_Service import Cumulative_Sum, OperatingDaysChecker
from microservices.Timetable_Service import stops_info_retriever
import xml.etree.ElementTree as ET
import re
from parser.parser import Parser
from parser.parser_by_file_types.xml_parser import get_nested_element, get_text_or_default
from typing import List, Dict, Tuple, Any, TypedDict

class TimetableParser:
    """
    Parses a list of TransXChange XML files -> extracts vehicle journeys, journey patterns, services_dict, operators_dict, and stop points into dictionaries

        > SERVICE NETWORK INFO: Journey Patterns, Operators and Stop_Points_Info are shared between all services_dict
        > SERVICE INFO: Services, Vehicle Journeys references SERVICE NETWORK INFO

    This class generates dictionaries for ONE SINGLE FILE for all the INFO -> then should be passed to a timetable object to generate timetable vectors
    """

    def __init__(self, file_str: str) -> None:

        self.file_str = file_str

        """
        Note for future parsing:
            > first so to vehicle journeys, for each vehicle journey -> get the JourneyPatternRef: this is the pattern that is should travel on
                        -> using JourneyPatternRef -> can find the corressponing JourneySection in Journey Pattern and so on
                        -> using JourneySection -> can build up the route and runtime
            > then go to Services -> (1) operating profile & descriptors can then be found with the ServiceRef
                                  -> (2) journey direction can also be found with the JourneySectionRef -> use this to determine whcih timetable object to merge into
        """

        # For reference individual vehicle journeys
        self.vehicle_journeys_list = []  # Vehicle Journeys: [{'OperatorRef': 'tkt_oid', 'JourneyPatternRef': 'jp_1', 'ServiceRef': 'PF0002431:21010068', 'DepartureTime': '08:05:00'}...
        self.services_dict = {}  # Services: {'PF0002431:21010068': {'Lines': ['84'], 'OutboundDescription': 'Potters Bar to St Albans', 'InboundDescription': 'St Albans to Potters Bar', 'DaysOfWeek': ['Sunday'], 'DaysOfOperation': ['GoodFriday' ...], 'PublicUse': 'true', 'JourneyPatterns': {'js_1': {'Direction': 'inbound', 'JourneyPatternSectionRefs': ['js_1']},...

        # For common reference
        self.journey_patterns_dict = {}  # Journey Pattern: {'jp_1': ['js_1'], 'jp_2': ['js_2'], ...
        self.operators_dict = {}  # Operators: {'tkt_oid': {'NationalOperatorCode': 'SULV', 'OperatorShortName': 'Sullivan Buses'}}...
        self.stop_points_dict = {}  # Stop Points: {'210021001800': {'CommonName': 'Potters Bar, o/s Bus Garage', 'Longitude': '-0.175405', 'Latitude': '51.697646'}, ...
        self.service_organizations_dict = {}

        print('-'*25)
        print(f'Timetable_Parser: processing {self.file_str}')

        # Fetches all the abovementioned attributes and store into dicts
        self.parse_file(self.file_str)

    @staticmethod
    def parse_duration(duration_str: str) -> timedelta:
        """

        Parses duration, which are in the format 'PT0S' or 'PT2M' into a timedelta object
        timedelta object allow adding and subtracting times more easily

        :param duration_str: string representation of duration, e.g., 'PT2M'
        :return: timedelta object specifying how long each duration is

        e.g., parse_duration('PT2M') should return timedelta(hours=0, minutes=2, seconds=0)
        """

        pattern = re.compile(
            r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?')  # match all strings that start with PT and have optional H, M, S
        match = pattern.match(duration_str)

        if not match:
            print('Duration {} does not match pattern PT??'.format(duration_str))
            return timedelta()  # return 0 if duration does not match, should normally match under TransXChange schema

        hours, minutes, seconds = match.groups()  # get the groups of the match
        # print(f'{duration_str} is matched to {minutes} min {seconds or 0} sec')
        return timedelta(
            hours=int(hours) if hours else 0,
            minutes=int(minutes) if minutes else 0,
            seconds=int(seconds) if seconds else 0
        )

    def parse_file(self, file_name: str) -> None:

        """

        Generates dictionaries for all relevant attributes in the XML file -> stored in the class attributes

        :param file_name: str -> file path to the XML file
        :return: None
        """
        try:
            handler = Parser(file_name).parser()  # get the XML parser using the extension

            root = handler.root  # extract root element as XML element
            self._parse_vehicle_journeys(root)
            self._parse_journey_runtimes(root)
            self._parse_services(root)
            self._parse_operators(root)
            self._parse_stop_points(root)
            self._parse_service_organisations(root)

        except FileNotFoundError:
            print(f"Error: File not found: {file_name}")

        except ET.ParseError as e:
            print(f"Error parsing XML: {e}")

        except AttributeError as e:
            print(f"Unable to parse xml file {self.file_str}: {e}")

    def _parse_service_organisations(self, root: ET.Element) -> None:
        """
        Parses <ServicedOrganisations> info from XML file -> generates dictionary (assigned to self.service_organizations_dict)

        :param root: xml.etree.ElementTree.Element -> root element of the XML file
        :return: None
        """
        self.service_organizations_dict = {}

        service_organizations_element = get_nested_element(root, 'ServicedOrganisations')

        if service_organizations_element is not None:
            for service_organization in service_organizations_element.findall('ServicedOrganisation'):
                holidays = []
                for date_range in service_organization.findall('Holidays/DateRange'):
                    start_date = get_text_or_default(date_range, 'StartDate')
                    end_date = get_text_or_default(date_range, 'EndDate')
                    holidays.append({'StartDate': start_date, 'EndDate': end_date})

                service_organization_data = {
                    'OrganisationCode': get_text_or_default(service_organization, 'OrganisationCode'),
                    'Name': get_text_or_default(service_organization, 'Name'),
                    'Holidays': holidays
                }

                self.service_organizations_dict[
                    service_organization_data['OrganisationCode']] = service_organization_data

    def _parse_vehicle_journeys(self, root: ET.Element) -> None:

        """
        Parses <VehicleJourneys> info from XML file -> generates list (assigned to self.vehicle_journeys_list)

        *EXAMPLE OUTPUT*
        Vehicle Journeys: [{'OperatorRef': 'tkt_oid', 'JourneyPatternRef': 'jp_1', 'ServiceRef': 'PF0002431:21010068',
                                'DepartureTime': '08:05:00'}, {'OperatorRef': 'tkt_oid', 'JourneyPatternRef': ...]

        :param root: xml.etree.ElementTree.Element -> root element of the XML file
        :return: None
        """

        vehicle_journeys_element: List[ET.Element] = get_nested_element(root, 'VehicleJourneys')

        if vehicle_journeys_element is not None:  # only if there are actually vehicle journeys under the tag

            for vehicle_journey in vehicle_journeys_element.findall(
                    'VehicleJourney'):  # use for loop as there are multiple <VehicleJourney>

                vehicle_journey = {
                    'OperatorRef': get_text_or_default(vehicle_journey, 'OperatorRef'),
                    'JourneyPatternRef': get_text_or_default(vehicle_journey, 'JourneyPatternRef'),
                    # only one journey pattern per vehicle journey
                    # journey pattern sections
                    'ServiceRef': get_text_or_default(vehicle_journey, 'ServiceRef'),
                    # unique id of service, can be referenced under the service tag
                    'DepartureTime': get_text_or_default(vehicle_journey, 'DepartureTime')
                    # string representation of the departure time, e.g., '09:05:00'
                }
                self.vehicle_journeys_list.append(vehicle_journey)

    def _parse_journey_runtimes(self, root: ET.Element) -> None:

        """
        Generates dictionary for all JourneyPatternSections in the XML file -> stored in self.journey_patterns_dict

        *Example Output*
        Journey Pattern Sections (i.e., Journey Runtimes):
        {'js_1': {'StopPoints': ['210021503240', '210021505080', ...],
            'MajorStop': [True, False, False, True, False, False, ...],
            'RunTimes': ['PT1M', 'PT4M', 'PT1M', 'PT2M', 'PT1M', ...],
            'WaitTimes': ['PT0S', 'PT0S', 'PT0S', 'PT0S', 'PT0S', ...]},
        'js_2': {...} ...}

        :param root: xml.etree.ElementTree.Element -> root element of the XML file
        :return: None
        """

        journey_pattern_sections_element: List[ET.Element] = get_nested_element(root,
                                                                                'JourneyPatternSections')  # get all tags within JourneyPatternSections tag as XML element

        if journey_pattern_sections_element is not None:  # only if there are actually journey pattern sections under the tag

            for journey_pattern_section in journey_pattern_sections_element.findall('JourneyPatternSection'):
                jps_id = journey_pattern_section.get(
                    'id')  # unique id of the journey pattern section, e.g., 'js_1', use .get() as tag is self closing
                last_stop_along_route_atco: str = [stop_point_ref.text for stop_point_ref in
                                                   journey_pattern_section.findall(
                                                       'JourneyPatternTimingLink/To/StopPointRef')][-1]
                last_timing_status_along_route: str = \
                    [ts.find('TimingStatus').text != 'otherPoint' if ts.find('TimingStatus') is not None else False for
                     ts
                     in journey_pattern_section.findall('JourneyPatternTimingLink/To')][-1]
                # get the StopPointRef of the last stop along the bus route

                journey_pattern_section = {
                    'StopPoints': [stop_point_ref.text for stop_point_ref in
                                   journey_pattern_section.findall('JourneyPatternTimingLink/From/StopPointRef')] + [
                                      last_stop_along_route_atco],  # add the last stop point to the list of stop points
                    # this is because we extract from the /From/ tag, hence missing the last /To/ tag
                    # note last_stop_along_route_atco is of type str, put it into [] to allow list concatenation

                    'MajorStop': [
                                     ts.find('TimingStatus').text != 'otherPoint' if ts.find(
                                         'TimingStatus') is not None else False
                                     for ts in journey_pattern_section.findall('JourneyPatternTimingLink/From')] + [
                                     last_timing_status_along_route],
                    # determined from timing status -> if timingStatus not otherPoint, we define it as a major stop
                    # if it is e.g., principalTimingPoint, ts.text == 'principalTimingPoint' will return True
                    # note <TimingStatus> could take values principalTimingPoint, timeInfoPoint, principalPoint, otherPoint
                    'RunTimes': [self.parse_duration(rt.text) for rt in
                                 journey_pattern_section.findall('JourneyPatternTimingLink/RunTime')],
                    # in format ['PT1M', ...]
                    'WaitTimes': [self.parse_duration(wt.text) if wt is not None else timedelta(minutes=0, seconds=0)
                                  for jptl in
                                  # put PT0S as default value, because if no wait time, it does not appear in the transXChange file
                                  journey_pattern_section.findall('JourneyPatternTimingLink/From') for wt in
                                  [jptl.find('WaitTime')]]
                }
                self.journey_patterns_dict[jps_id] = journey_pattern_section

    def _parse_services(self, root: ET.Element) -> None:

        """

        Parses <Lines> and <OperatingProfile> info from XML file -> generates dictionary (assigned to self.journey_pattern_dict)

        *EXAMPLE OUTPUT*
        Services: {'PF0002431:21010068': {'Lines': ['84'], 'OutboundDescription': 'Potters Bar to St Albans',
        'InboundDescription': 'St Albans to Potters Bar', 'DaysOfWeek': ['Sunday'], 'DaysOfOperation':
        ['GoodFriday', 'NewYearsDay', ... ], 'PublicUse': 'true', 'JourneyPatterns': {'js_1': {'Direction': 'inbound',
        'JourneyPatternSectionRefs': ['js_1']}, 'js_2': ...
        """

        services_element: ET.Element = get_nested_element(root,
                                                          'Services')  # get all tags within Services tag as XML element

        if services_element is not None:  # if there are services_dict in the XML file
            for service in services_element.findall('Service'):
                service_code = get_text_or_default(service,
                                                          'ServiceCode')  # if ServiceCode tag is not present, default is ''

                service_data = {
                    'Lines': [line.text for line in service.findall('Lines/Line/LineName')],
                    'OutboundDescription': get_text_or_default(service,
                        'Lines', 'Line', 'OutboundDescription', 'Description'),
                    # Description is wrapped within OutboundDescription tag
                    'InboundDescription': get_text_or_default(service,
                        'Lines', 'Line', 'InboundDescription', 'Description'),
                    # Description is wrapped within InboundDescription tag
                    'DaysOfWeek': [day.tag for day in
                                   service.findall('OperatingProfile/RegularDayType/DaysOfWeek/*')] or
                                   ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'],
                    # use /* as DaysOfWeek tags are self-closing tags
                    'DaysOfNonOperation': [day.tag for day in
                                           service.findall(
                                               'OperatingProfile/BankHolidayOperation/DaysOfNonOperation/*')],
                    # use /* as DaysOfOperation tags are self-closing tags
                    'PublicUse': bool(get_text_or_default(service, 'PublicUse', default=False)),
                    # convert to bool to simplify logic & conserve memory
                    # False for company shuttle
                    'JourneyPatterns': {}
                }

                # Get Directions and JourneyPatternSectionRefs for each JourneyPattern
                standard_service = get_nested_element(service,
                                                      'StandardService')  # get all tags within StandardService tag as XML element
                if standard_service is not None:

                    for journey_pattern in standard_service.findall(
                            'JourneyPattern'):  # could have multiple JourneyPattern(s) in a service
                        journey_pattern_id = journey_pattern.get('id')  # unique id of the journey pattern, e.g., 'jp_1'
                        journey_pattern_data = {
                            'Direction': get_text_or_default(journey_pattern, 'Direction',
                                                                  default='Not available'),
                            'JourneyPatternSectionRefs': [element.text for element in
                                                          journey_pattern.findall('JourneyPatternSectionRefs')]
                            # take values Outbound/ Inbound/ Circular etc.
                        }
                        service_data['JourneyPatterns'][journey_pattern_id] = journey_pattern_data

                self.services_dict[service_code] = service_data

    def _parse_operators(self, root: ET.Element) -> None:

        """

        Parses <Operators> info from XML file -> generates dictionary (assigned to self.operators_dict)
        Does not return anything, but stores the dictionary in self.operators_dict

        :param root: xml element of the root of the XML file
        :return: None
        """

        operators_element = get_nested_element(root, 'Operators')

        if operators_element is not None:
            for operator in operators_element.findall('Operator'):  # could have multiple operators in the XML file
                operator_id = operator.get('id')  # unique id of the operator, e.g., 'tkt_oid', it is self closing
                operator_data = {
                    'NationalOperatorCode': get_text_or_default(operator, 'NationalOperatorCode'),
                    'OperatorShortName': get_text_or_default(operator, 'OperatorShortName')
                }
                self.operators_dict[operator_id] = operator_data

    def _parse_stop_points(self, root: ET.Element) -> None:

        """

        Parses and returns dictionary of the stopPoints info, stored in self.stop_points_dict
        Note self.stop_points_dict is a dictionary of dictionaries
        Dictionary has key StopPointRef (which corressponds to a unique atcocode)
        Dictionary takes values {'CommonName': _, 'Latitude': _, 'Longitude': _}

        :param root: xml element of the root of the XML file
        :return: None
        """

        stop_points_element = get_nested_element(root, 'StopPoints')
        if stop_points_element is not None:
            for stop_point in stop_points_element.findall('AnnotatedStopPointRef'):  # iterate through each sto
                stop_point_ref = get_text_or_default(stop_point, 'StopPointRef')  # get the atco code of stop
                stop_point_data = {
                    'CommonName': (get_text_or_default(stop_point, 'CommonName')).lstrip().rstrip(),
                    # moves emty spaces to the left and right
                    'Longitude': float(get_text_or_default(stop_point, 'Location', 'Longitude', default=0)),
                    'Latitude': float(get_text_or_default(stop_point, 'Location', 'Latitude', default=0))
                }

                if stop_point_data['Latitude'] == stop_point_data['Longitude'] == 0 and stop_point_ref:
                    try:
                        print(f'Stop Point {stop_point_ref} has no lat/ long info. Retrieving data from database.')
                        temp_handler = stops_info_retriever.StopsInfoRetriever()
                        result = temp_handler.get_lat_long_from_atco_code(atco_code=stop_point_ref)

                        latitude, longitude = result['latitude'], result['longitude']

                        if latitude is not None and longitude is not None:
                            stop_point_data['Latitude'] = latitude
                            stop_point_data['Longitude'] = longitude
                        else:
                            pass  # keep the default 0 values

                    except Exception:
                        pass  # keep the default 0 values

                self.stop_points_dict[stop_point_ref] = stop_point_data


    def output_dictionaries(self):
        print("Vehicle Journeys:", self.vehicle_journeys_list)
        print()
        print("Journey Pattern Sections (i.e., Journey Runtimes):", self.journey_patterns_dict)
        print()
        print("Services:", self.services_dict)
        print()
        print("Operators:", self.operators_dict)
        print()
        print('Service Organizations:', self.service_organizations_dict)
        print()
        print("Stop Points:", self.stop_points_dict)
        print()


class TimetableGenerator:
    """
        Processes a list of timetable files and generates timetable vectors for valid services.

        1. Loops through each file and skips files that do not match the current date or are not for public use.
        2. For each remaining file, computes all the arrival times to create:
            - Timetable vector: [arrival_time_at_stop_1, arrival_time_at_stop_2, ...]
            - Stop point vector: [stop_point_ref_1, stop_point_ref_2, ...]
            - Major stop boolean vector: [major_stop_1, major_stop_2, ...]
        """

    def __init__(self, timetable_files_list: List[str], date: datetime) -> None:

        """
        Initializes class with a list of timetable files.

        :param timetable_files_list: List of file paths to the timetable files
        :param date: datetime object of the date to generate the timetable for
        """
        self.__timetable_files_list = timetable_files_list
        self.stop_points_dict = {}  # use class attributes as different services share the same stop points references
        self.date = date

    def process_timetables(self) -> tuple[dict[Any, Any], TypedDict] | tuple[dict, TypedDict]:
        """
        Processes all the timetable files and generates the timetable vectors for the valid services.

        :return: None
        """
        # get the valid services and the filename
        valid_services = self._get_valid_services()
        try:
            selected_filename = valid_services['file_name']
            selected_service_ids = valid_services['valid_services_ids']

        except KeyError:
            print('-'*25)
            print('Timetable Parser: No valid services found')
            return {}, {}

        else:
            timetable_parser = TimetableParser(file_str=selected_filename)  # parse the valid file only
            print(f'Extracted Full Timetable from file {selected_filename}')
            parsed_timetable = self._generate_timetables(parser=timetable_parser,
                                                         valid_service_ids=selected_service_ids)
            return parsed_timetable, self.stop_points_dict

    def _get_valid_services(self) -> dict[str, list[Any] | str] | dict[Any, Any]:

        """
        Selects the valid service for the given date and generates the timetable for the selected service

        :return: a dictionary of list: {filename: _, services: []}
        """

        valid_services_ids = []
        for file_name in self.__timetable_files_list:  # iterates through every single file in the timetable_files
            timetable_parser = TimetableParser(file_str=file_name)
            service_organizations = timetable_parser.service_organizations_dict

            # checks if the serviced organization is operating on self.date
            if not self.__is_serviced_organization_operating(serviced_organization_dict=service_organizations):
                print(
                    f"File '{file_name}' is not in the operating period of {list(timetable_parser.service_organizations_dict.keys())}")
                continue  # skip the file if the organization is not operating

            for service_id, service_info in timetable_parser.services_dict.items():  # checks through each service in the one file
                if self.__is_service_operating(service_id=service_id, service_info=service_info):
                    valid_services_ids.append(
                        service_id)  # add the service to the list of valid services so that all be processed

            if valid_services_ids != []:
                return {'file_name': file_name,
                        'valid_services_ids': valid_services_ids}  # return here as only one file would be valid

        return {}  # if no valid services are found

    def __is_service_operating(self, service_id: str, service_info: dict) -> bool:
        """

        Determines from a dictionary of service info if the service operates on the given date

        :param service_id: string of the service id
        :param service_info: dictionary of service info
        :return: boolean, true if the service operates
        """
        days_of_week = service_info['DaysOfWeek']
        non_operating_holidays = service_info['DaysOfNonOperation']
        public_use = service_info['PublicUse']

        if not self.__check_operating_day(service_id, days_of_week):
            return False

        if not self.__check_non_operating_holiday(service_id, non_operating_holidays):
            return False

        if not self.__check_public_use(service_id, public_use):
            return False

        print(f'Service {service_id} is a valid route operation. ({days_of_week})')
        return True

    def __check_operating_day(self, service_id: str, days_of_week: list) -> bool:
        """
        Checks if the service operates on the given day of the week.

        :param service_id: string of the service id
        :param days_of_week: list of days of the week the service operates
        :return: boolean, true if the service operates on the given day
        """
        if not self.__is_normal_working_day(operating_days=days_of_week):
            print(
                f'Service {service_id} is not operating on {datetime.strftime(self.date, "%A")}, operates on {days_of_week}')
            return False
        return True

    def __check_non_operating_holiday(self, service_id: str, non_operating_holidays: list) -> bool:
        """
        Checks if the service operates on the given date, considering public holidays.

        :param service_id: string of the service id
        :param non_operating_holidays: list of public holidays the service does not operate on
        :return: boolean, true if the service operates on the given date
        """
        if not self.__is_not_non_operating_holiday(non_operating_holidays):
            print(f'Service {service_id} is not operating on {datetime.strftime(self.date, "%Y-%m-%d")}, '
                  f'it is a public holiday (Does not operate on {non_operating_holidays})')
            return False
        return True

    def __check_public_use(self, service_id: str, public_use: bool) -> bool:
        """
        Checks if the service is for public use.

        :param service_id: string of the service id
        :param public_use: boolean indicating if the service is for public use
        :return: boolean, true if the service is for public use
        """
        if not public_use:
            print(f'Service {service_id} is not for public use')
            return False
        return True

    def __populate_journey_pattern_details(self, service_info: dict, journey_patterns: dict) -> dict:
        """
        Populates journey pattern details from service info and journey patterns

        :param service_info: Dict of service info
        :param journey_patterns: Dict of journey pattern info
        :return: Dict of populated journey pattern details
        """
        journey_pattern_details = {}

        for journey_pattern_id, journey_pattern_info in service_info['JourneyPatterns'].items():
            journey_pattern_section_refs = journey_pattern_info['JourneyPatternSectionRefs']
            direction = journey_pattern_info['Direction']

            # initialize everytime as they are different for every journey pattern
            stop_points, major_stops, run_times, wait_times, timetable_offsets = [], [], [], [], []

            for section_id in journey_pattern_section_refs:  # note section_id is <JourneyPatternSectionRefs> in the XML file, e.g., 'js_1'
                section_info = journey_patterns[section_id]
                section_details = self.__extract_journey_pattern_section_details(section_info)
                stop_points += section_details['stop_points']
                major_stops += section_details['major_stops']
                run_times += section_details['run_times']
                wait_times += section_details['wait_times']

            timetable_offsets = self.__compute_timetable_offsets(run_times,
                                                                 wait_times)  # add them together cumulatively

            journey_pattern_details[journey_pattern_id] = {
                'stop_points': stop_points,
                'major_stops': major_stops,
                'timetable_offset_list': timetable_offsets,
                'direction': direction
            }

        return journey_pattern_details

    def __extract_journey_pattern_section_details(self, section_info: dict) -> dict:
        """
        Extracts details from a journey pattern section and returns them in a dictionary.

        :param section_info: Dictionary containing journey pattern section information.
        :return: Dictionary containing extracted details.
        """
        return {
            'stop_points': section_info['StopPoints'],
            'major_stops': section_info['MajorStop'],
            'run_times': section_info['RunTimes'],
            'wait_times': section_info['WaitTimes']
        }

    def __compute_arrival_times(self, vehicle_journey_info: dict, services_data: dict,
                                journey_patterns_data: dict) -> Tuple[str, Dict]:
        """
        Computes the arrival times for a given vehicle journey

        :param vehicle_journey_info: Dict containing vehicle journey info
        :param services_data: Dict containing services info
        :param journey_patterns_data: Dict containing journey patterns info
        :return: Tuple with direction and a dict with arrival times vector, stop points, and major stops
        """

        direction, service_ref, journey_pattern_ref = self.__extract_route_attributes(
            vehicle_journey_info=vehicle_journey_info,
            services_data=services_data)

        departure_time = vehicle_journey_info['DepartureTime']
        route_details = journey_patterns_data[service_ref][journey_pattern_ref]
        arrival_times_vector = self.__calculate_arrival_times_vector(
            # cumulative sum of run times and wait times added to departure time
            timetable_offset_list=route_details['timetable_offset_list'],
            departure_time=departure_time)

        return direction, {
            'arrival_times_vector': arrival_times_vector,
            'stop_points': route_details['stop_points'],
            'major_stops': route_details['major_stops']
        }

    def __extract_route_attributes(self, vehicle_journey_info: dict, services_data: dict) -> Tuple[str, str, str]:
        """
        Extracts route attributes from the vehicle journey information and services data

        :param vehicle_journey_info: Dict of vehicle journey information
        :param services_data: Dict of services information
        :return: Tuple containing direction, service reference, and journey pattern references
        """

        service_ref = vehicle_journey_info['ServiceRef']
        journey_pattern_ref = vehicle_journey_info['JourneyPatternRef']
        service_details = services_data[service_ref]
        direction = service_details['JourneyPatterns'][journey_pattern_ref]['Direction']

        return direction, service_ref, journey_pattern_ref

    def _generate_timetables(self, parser: TimetableParser, valid_service_ids: list) -> dict:
        """
        Generates timetables for the valid services

        :param parser: TimetableParser object to parse the timetable file
        :param valid_service_ids: list of valid service IDs
        :return: Dict containing timetables
        """
        timetables = {}

        for _ in valid_service_ids:
            self.__add_stop_points(parser.stop_points_dict)

            service_journey_details = self.__populate_service_journey_details(parser)

            for vehicle_journey in parser.vehicle_journeys_list:
                direction, timetable_info = self.__compute_arrival_times(
                    vehicle_journey_info=vehicle_journey,
                    services_data=parser.services_dict,
                    journey_patterns_data=service_journey_details
                )
                timetable_info['operator_info'] = parser.operators_dict

                if direction not in timetables:
                    timetables[direction] = []
                timetables[direction].append(timetable_info)

        return timetables

    def __populate_service_journey_details(self, parser: TimetableParser) -> dict:
        """
        Populates service journey details from the parser.

        :param parser: TimetableParser object to parse the timetable file.
        :return: Dictionary containing service journey details.
        """
        service_journey_details = {}
        journey_patterns = parser.journey_patterns_dict

        for service_id, service_info in parser.services_dict.items():
            journey_pattern_detail = self.__populate_journey_pattern_details(
                service_info=service_info,
                journey_patterns=journey_patterns
            )
            service_journey_details[service_id] = journey_pattern_detail

        return service_journey_details

    def __add_stop_points(self, stop_points_dict: dict) -> None:
        """
        Compares each element in stop_points_dict -> adds them to self.stop_points_dict if they are not already in the dictionary

        :param stop_points_dict: dictionary of stop point info
        :return: None
        """
        for stop_point_ref, stop_point_info in stop_points_dict.items():
            if stop_point_ref not in self.stop_points_dict:
                self.stop_points_dict[stop_point_ref] = stop_point_info

    def __calculate_arrival_times_vector(self, timetable_offset_list: List[timedelta], departure_time: str) -> list[
        str]:

        departure_time = datetime.strptime(departure_time, '%H:%M:%S')
        timetable_vector = [departure_time] + [departure_time + offset for offset in timetable_offset_list]
        return [datetime.strftime(arrival_time, '%H:%M') for arrival_time in timetable_vector]

    def __compute_timetable_offsets(self, run_times: List[timedelta],
                                    wait_times: List[timedelta]) -> List[timedelta]:
        """
        Computes the timetable offsets by summing run times and wait times, then calculating the prefix sum

        :param run_times: List of run times as timedelta objects
        :param wait_times: List of wait times as timedelta objects
        :return: List of timetable offsets as timedelta objects
        """
        operational_times = [run + wait for run, wait in zip(run_times, wait_times)]
        operation_times_offset = Cumulative_Sum.VectorPrefixSum(operational_times).compute_prefix_sum()
        return operation_times_offset

    def __get_operating_days_checker(self) -> OperatingDaysChecker.OperatingDaysChecker:
        """
        Creates and returns an instance of OperatingDaysChecker for the current date
        So that we don't have to pass in the date every time we need to check operating days

        :return: OperatingDaysChecker instance
        """
        return OperatingDaysChecker.OperatingDaysChecker(date=self.date)

    def __is_normal_working_day(self, operating_days: list) -> bool:
        """
        Checks if given date is a normal working day based on the operating days list

        :param operating_days: List of operating days, e.g., ['Monday', 'Tuesday']
        :return: True if it is a normal working day, False otherwise
        """
        working_day_handler = self.__get_operating_days_checker()
        return working_day_handler.is_operating_day(operating_day_list=operating_days)

    def __is_not_non_operating_holiday(self, holidays_list: list) -> bool:
        """
        Checks if the given date is not a non-operating holiday based on the holidays list

        :param holidays_list: List of holidays
        :return: True if it is not a non-operating holiday, False otherwise
        """
        holiday_day_handler = self.__get_operating_days_checker()
        return holiday_day_handler.is_not_public_holiday(holiday_names_list=holidays_list)

    def __is_serviced_organization_operating(self, serviced_organization_dict: dict) -> bool:
        """
        Checks if the serviced organization is operating on the given date.

        :param serviced_organization_dict: Dictionary containing serviced organization data.
        :return: True if the organization is operating, False otherwise.
        """
        if not serviced_organization_dict:
            return True  # if there are no serviced organizations, it always operates

        for org_data in serviced_organization_dict.values():
            for holiday in org_data['Holidays']:
                start_date = datetime.strptime(holiday['StartDate'], '%Y-%m-%d').date()
                end_date = datetime.strptime(holiday['EndDate'], '%Y-%m-%d').date()

                if start_date <= self.date.date() <= end_date:  # today is within one of the holidays
                    return False
        return True


if __name__ == '__main__':

    # test code for valid timetables
    file_1 = 'SULV_84_SULVPF00024312101006884_20220402_-_6ef3d4d3-4ec1-4e24-b330-fd98245c9d94.xml'
    file_2 = 'SULV_84_SULVPF00024312101006884_20220828_-_885f0062-9224-4d1a-95ec-3c6beff958c5.xml'
    file_3 = 'SULV_84_SULVPF00024312101006884_20220828_-_b197246a-e32a-4a06-b328-c22c17a59d67.xml'
    file_4 = 'SULV_84_SULVPF00024312101006884_20240601_-_cd797b1e-4e43-44e3-a0ec-de428050aea4.xml'
    file_invalid = 'invalid.xml'

    handler = TimetableGenerator(timetable_files_list=[file_1, file_2, file_3, file_4],
                                 date=datetime(year=2025, month=2, day=4))
    timetable, stop_points = handler.process_timetables()
    print('---------------------------------------------------')
    for dir, dir_values in timetable.items():
        print(f'DIRECTION {dir.upper()}')
        for i, timetable_info in enumerate(timetable[dir]):
            print(f'Timetable {i + 1}')
            for timetable_attribute, timetable_attribite_details in timetable_info.items():
                print(str(timetable_attribute)[0:60]+'...')
                print(str(timetable_attribite_details)[0:60] + '...')
            print('-'*25)

    for atco_code, stop_point_info in stop_points.items():
        print(f'{atco_code}: {stop_point_info}')

    # or access the elements directly
    print(timetable)
    print(stop_points)


    # test code for invalid timetables
    file_invalid = 'invalid.xml'
    handler = TimetableGenerator(timetable_files_list=[file_invalid, None],
                                 date=datetime(year=2025, month=12, day=25))
    timetable, stop_points = handler.process_timetables()

    print(timetable) # use this to get access to the full timetable
    print(stop_points) # gives dict of all stops
