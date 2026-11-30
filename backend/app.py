from flask import Flask, request, jsonify
from flask_cors import CORS
import asyncio
import copy
from datetime import datetime, timezone

from service.UserLocationServiceEndpoint import UserLocationServiceEndpoint
from service.BusLocationServiceEndpoint import BusLocationServiceEndpoint, OutputDictionaryTransformer
from service.TimetableServiceEndpoint import TimetableServiceEndPoint
from microservices.Bus_Live_Location_Service import ServiceTagger

app = Flask(__name__)
CORS(app, resources={r"/*": {"origins": "*"}})  # Enable CORS for all routes and origins

@app.route('/location', methods=['GET'])
def get_location_info():
    """
    Provides the location information based on the supplied query parameters

    Takes in either (1) postcode, (2) latitude and longitude, or (3) easting and northing

    :return: JSON response containing lat, long, postcode, atco-code, easting, northing, region name etc.
    """
    postcode = request.args.get('postcode')
    latitude = request.args.get('latitude')
    longitude = request.args.get('longitude')
    easting = request.args.get('easting')
    northing = request.args.get('northing')

    latitude_longitude = [float(latitude), float(longitude)] if latitude and longitude else None
    easting_northing = [int(easting), int(northing)] if easting and northing else None

    if not (postcode or (latitude and longitude) or (easting and northing)):
        return jsonify({'error': "At least one of 'postcode', 'latitude and longitude', or 'easting and northing' must be provided"}), 400

    location_service = UserLocationServiceEndpoint(postcode=postcode, latitude_longitude=latitude_longitude, easting_northing=easting_northing)
    location_info = location_service.retrieve_location_info()

    return jsonify(location_info)

@app.route('/routes', methods=['GET'])
def get_routes_from_atco_code():
    """
    Takes in a JSON body with the local atco code

    :return: a dictionary with keys as the route number and values as (Operator name, Operator noc)
    """
    atco_code = request.args.get('atco_code')
    if not atco_code:
        return jsonify({'error': 'atco_code is required'}), 400
    routes = TimetableServiceEndPoint().get_routes_from_atco_code(atco_code)
    routes = {key: {'operator_name': value[0], 'operator_noc': value[1]} for key, value in routes.items()}

    return jsonify(routes)


@app.route('/timetables', methods=['GET'])
def get_timetable_by_atco_route_noc():
    """

    Takes in JSON body with the atco_code, route_number, noc, date_to_search_from_ISO8601, latitude, longitude
    Finds and returns the relevant timetable
    date_to_search_from_ISO8601 example: 2024-08-27T17:00:00+00:00, use %2B for + in the URL

    :return: JSON response containing:
        - closest_stops (dictionary of dictionaries) - keys are the reference code, values are 'CommonName', 'Longitude' and 'Latitude'
        - timetables (dictionary of dictionaries) - keys are directions (e.g., inbound), values are 'arrival_time' (at the closest stop),
                        'stop_points' (list of stop point reference codes in order),
                        'arrival_time' (list of arrival time, string, in order at each stop),
                        'major_stop' (sorted_lst of boolean, indicating whether each stop is a major stop or not',
                        'operator_info' (dictionary containing key as the operator reference code, values such as 'OperatorShortName')
        - stop_points (dictionary)
        - remarks (str) -> any remarks about errors or warnings, None if no errors raised
    """
    atco_code = request.args.get('atco_code')
    route_number = request.args.get('route_number')
    noc = request.args.get('noc')
    date_to_search_from_ISO8601 = request.args.get('date_to_search_from_ISO8601')
    latitude = request.args.get('latitude')
    longitude = request.args.get('longitude')

    # check if all parameters are supplied
    if not all([atco_code, route_number, noc, date_to_search_from_ISO8601, latitude, longitude]):
        return jsonify({
                           'error': "Parameters 'atco_code', 'route_number', 'noc', 'date_to_search_from_ISO8601', 'latitude', 'longitude' are required"}), 400

    try:
        latitude = float(latitude)
        longitude = float(longitude)
    except ValueError:
        return jsonify({'error': 'Invalid coordinate format'}), 400

    print(f"fetching timetable with data : {atco_code}, {route_number}, {noc}, {date_to_search_from_ISO8601}, ({latitude}, {longitude})")

    services = TimetableServiceEndPoint().get_timetable_by_atco_route_noc(
        atco_code=atco_code,
        route_number=route_number,
        noc=noc,
        date_to_search_from_ISO8601=date_to_search_from_ISO8601,
        coordinate_to_search_from=(latitude, longitude)
    )
    return jsonify(services)


@app.route('/vehicle_location_bounding_box', methods=['GET'])
def get_bus_location_with_bounding_box():
    """
    Get all the buses that is currently within a box defined by four cooridnates

    :return: json object of all vehicle locations
    """
    min_lat = request.args.get('min_lat')
    max_lat = request.args.get('max_lat')
    min_lon = request.args.get('min_lon')
    max_lon = request.args.get('max_lon')

    if not all([min_lat, max_lat, min_lon, max_lon]):
        return jsonify({'error': "Parameters 'min_lat', 'max_lat', 'min_lon', 'max_lon' are required"}), 400

    service = BusLocationServiceEndpoint().get_bus_location_by_bounding_box(min_lat=min_lat, max_lat=max_lat, min_lon=min_lon, max_lon=max_lon)
    return jsonify(service)



@app.route('/vehicle_location', methods=['GET'])
def get_bus_location_without_service_tagging():
    """
    Takes in JSON body with the route_number, noc
    Finds and returns the relevant vehicle location

    """
    line_ref = request.args.get('route_number')
    noc = request.args.get('noc')

    if not all([line_ref, noc]): return jsonify({'error': "Parameters 'noc' and 'route_number' are required"}), 400

    services = BusLocationServiceEndpoint().get_bus_location_without_tagging(
        line_ref=line_ref,
        noc=noc
    )
    return jsonify(services)


@app.route('/live_bus_location_timetable', methods=['GET'])
async def get_bus_location_with_service_tagging():
    """

    Asynchronously call both get_timetable and get_vehicle_location
    if timetable is not available, return vehicle location only
    if timetable is available, tag the vehicle location with the timetable information

    Should only be used for live tracking, so no date is required

    :return: dictionary containing timetable and vehicle location information

    """
    line_ref = request.args.get('route_number')
    noc = request.args.get('noc')
    atco_code = request.args.get('atco_code')
    latitude = request.args.get('latitude')
    longitude = request.args.get('longitude')

    if not all([line_ref, noc, atco_code, latitude, longitude]):
        return jsonify({
            'error': "Parameters 'noc', 'route_number', 'atco_code', 'latitude', 'longitude' are required"}), 400

    try:
        latitude = float(latitude)
        longitude = float(longitude)
    except ValueError:
        return jsonify({'error': 'Invalid coordinate format'}), 400

    async def fetch_timetable():
        now_utc = datetime.now(timezone.utc)
        print(f"fetching timetable with data : {atco_code}, {line_ref}, {noc}, {now_utc}, ({latitude}, {longitude})")

        return TimetableServiceEndPoint().get_timetable_by_atco_route_noc(
            atco_code=atco_code,
            route_number=line_ref,
            noc=noc,
            date_to_search_from_ISO8601=f"{now_utc.strftime('%Y-%m-%dT%H:%M:%S')}+00:00",
            coordinate_to_search_from=(latitude, longitude)
        )

    async def fetch_vehicle_location():
        return BusLocationServiceEndpoint().get_bus_location_without_tagging(
            line_ref=line_ref,
            noc=noc
        )

    timetable_task = asyncio.create_task(fetch_timetable())
    vehicle_location_task = asyncio.create_task(fetch_vehicle_location())

    service_timetable = await timetable_task
    vehicle_location = await vehicle_location_task

    if service_timetable['remarks'] is None:
        # Tag vehicle location with timetable information
        print('Tagging vehicle location with timetable information')
        tagged_vehicle_locations = ServiceTagger.ServiceTagger(
            vehicle_locations=vehicle_location,
            timetable= copy.deepcopy(service_timetable)
        ).tag_buses()

        if tagged_vehicle_locations['remarks'] is None:
            print('Endpoints - Tagging successful')

            output_dict = OutputDictionaryTransformer(input_dict={
                'timetable': service_timetable,
                'vehicle_location': tagged_vehicle_locations['response']
            }).transform()

            return jsonify(output_dict)

    output_dict = OutputDictionaryTransformer(input_dict={
        'timetable': service_timetable,
        'vehicle_location': vehicle_location
    }).transform()

    return jsonify(output_dict)


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=False)
