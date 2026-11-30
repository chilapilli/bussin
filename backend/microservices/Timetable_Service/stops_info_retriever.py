import datetime, os, config
import pandas as pd
import api_endpoints.api_client
import determination.Location_Service.Coordinate_Transformer
from database_interactions import db_connector
from utils.type_checker import _is_internet_available

class StopsInfoRetriever:
    """
    Retrieves lat, long and stop name for a given ATCO code
    """

    def __init__(self):
        """
        Initializes the database handler
        Creates the stop points table if it doesn't already exist
        """
        self.handler = db_connector.DB(db_name=config.DB_NAME)
        self._create_table_if_not_exist()
        self.__bus_stop_point_file_name = config.STOP_POINTS_TEMP_FILE_NAME

    def get_lat_long_from_atco_code(self, atco_code: str) -> dict:
        """
        Retrieves the latitude and longitude of a bus stop given its ATCO code.

        :param atco_code: str of the bus stop atco code
        :return: dictionary of {'latitude': float, 'longitude': float}, or {'latitude': None, 'longitude': None} if no results are found
        """
        self._update_if_needed()
        results = self._fetch_stop_point_data(atco_code=atco_code, data_cols=['Latitude', 'Longitude', 'Easting', 'Northing'])
        return self._process_stop_point_data(results=results, atco_code=atco_code)

    def get_stop_name_by_atco_code(self, atco_code: str) -> str:
        """
        Retrieves the name a bus stop given its ATCO code.

        :param atco_code: str of the bus stop atco code
        :return: str of the stop name, 'unknown' if not found
        """
        self._update_if_needed()
        results = self._fetch_stop_point_data(atco_code=atco_code, data_cols=['CommonName'])
        try: stop_name = results[0]['CommonName']
        except IndexError:
            print('Stop Info Retriever: No results found for ATCO code {}'.format(atco_code))
            return None
        else: return stop_name

    def _fetch_stop_point_data(self, atco_code: str, data_cols: list) -> list:
        """
        Fetches stop point data from the database for a given ATCO code.

        :param atco_code: str of the bus stop atco code
        :return: list of dictionaries containing stop point data
        """
        return self.handler.get_rows_by_condition(
            col_list=data_cols,
            condition_dict={'ATCOCode': atco_code},
            table_str=config.STOP_POINTS_TABLE_NAME
        )

    def _process_stop_point_data(self, results: list, atco_code: str) -> dict:
        """
        Processes the fetched stop point data to return latitude and longitude.

        :param results: list of dictionaries containing stop point data
        :return: dictionary of {'latitude': float, 'longitude': float}, or {'latitude': None, 'longitude': None} if no results are found
        """
        try:
            results = results[0]  # as results are returned as a list of dictionaries, but there should only be one result due to primary key constraint
        except IndexError:  # when no results are found
            print("Stop Info Retriever: No results found for ATCO code '{}'".format(atco_code))
            return {'latitude': None, 'longitude': None}

        latitude, longitude = results['Latitude'], results['Longitude']
        easting, northing = results['Easting'], results['Northing']

        if latitude and longitude:
            return {'latitude': latitude, 'longitude': longitude}
        elif easting and northing:
            latitude, longitude = self._convert_easting_northing_to_lat_long(easting, northing)
            return {'latitude': latitude, 'longitude': longitude}
        else:
            return {'latitude': None, 'longitude': None}

    def _convert_easting_northing_to_lat_long(self, easting: int, northing: int) -> list:
        """
        Converts easting and northing coordinates to latitude and longitude.

        :param easting: int of the easting coordinate
        :param northing: int of the northing coordinate
        :return: list of [latitude: float, longitude: float]
        """
        coordinate_transform_handler = determination.Location_Service.Coordinate_Transformer.Coordinate_Transformer(
            easting_northing_list=[easting, northing]
        )
        return coordinate_transform_handler.latitude_longitude_list

    def _update_if_needed(self) -> None:
        """
        Updates the stop points data in the database if the last update was too long ago or the table is empty.

        :return: None
        """
        write_timestamp = self.handler.get_write_timestamp(table_str=config.STOP_POINTS_TABLE_NAME)

        if isinstance(write_timestamp, str):
            write_timestamp = datetime.datetime.fromisoformat(write_timestamp)

        # check if there were previous writes
        if write_timestamp is None: # meaning that no previous writes had ever been made to the table
            if _is_internet_available(): self._update()
            else:
                print('Stop Info Retriever: No internet connection available to update stop points. No writes had been made to the table')
            return

        # check if table is empty
        if self.handler.is_table_empty(table_str=config.STOP_POINTS_TABLE_NAME): return self._update()

        # check if the last update was too long ago
        days_difference = (datetime.datetime.now() - write_timestamp).days
        print(f'Stop Info Retriever: Stop Points Table is last updated {days_difference} days ago')
        if days_difference > config.DB_STOP_POINTS_TABLE_UPDATE_INTERVAL_INT_IN_DAYS and _is_internet_available():
            self._update()

    def _update(self) -> None:
        """
        Downloads and inserts the stop points data into the database.

        :return: None
        """
        self._download_stop_points_dataset()
        self._insert_stop_points_into_table(file_name=self.__bus_stop_point_file_name)

    def _create_table_if_not_exist(self) -> None:
        """
        Creates the stop points table in the database if it doesn't already exist.

        :return None
        """
        self.handler.create_table(
            table_str=config.STOP_POINTS_TABLE_NAME,
            attributes_types_dict={
                'ATCOCode': 'VARCHAR(15)',
                'CommonName': 'VARCHAR(80)',
                'Latitude': 'FLOAT(4)',
                'Longitude': 'FLOAT(4)',
                'Easting': 'INT',
                'Northing': 'INT'
            },
            additional_SQL_clause='PRIMARY KEY (ATCOCode)'
        )

    def _download_stop_points_dataset(self) -> None:
        """
        Downloads the stop points dataset from the NAPTAN API.
        File is downloaded to local directory.

        :return: None
        """
        handler = api_endpoints.api_client.APIClient(base_url=config.STOP_POINTS_NATPAN_BASE_URL)
        handler.download_file(
            endpoint=config.STOP_POINTS_NAPTAN_ENDPOINT,
            file_path=self.__bus_stop_point_file_name
        )

    def _insert_stop_points_into_table(self, file_name: str) -> None:
        """
        Inserts stop points data from a CSV file into the database table.
        Deletes temporary file after insertion.

        :param file_name: str of the file name containing the stop points data
        :return: None
        """
        chunk_size = 5000
        for chunk in pd.read_csv(file_name, chunksize=chunk_size):
            columns_of_interest = ['ATCOCode', 'CommonName', 'Latitude', 'Longitude', 'Easting', 'Northing', 'Status']
            chunk = self._add_missing_columns(chunk, columns_of_interest)
            chunk = self._replace_null_values(chunk)
            self._process_and_insert_rows(chunk)
        print('Stop Info Retriever: All stop points inserted into table')
        self._clear_temp_files()

    def _add_missing_columns(self, chunk: pd.DataFrame, columns_of_interest: list) -> pd.DataFrame:
        """
        Adds missing columns with default values to the chunk.

        :param chunk: pd.DataFrame of the current chunk
        :param columns_of_interest: list of columns to check and add if missing
        :return: pd.DataFrame with missing columns added
        """
        for column in columns_of_interest:
            if column not in chunk.columns:
                if column in ['Latitude', 'Longitude']:
                    chunk[column] = 0.0
                if column in ['Easting', 'Northing']:
                    chunk[column] = 0
                if column == 'CommonName':
                    chunk[column] = 'Unknown'
        return chunk[columns_of_interest]

    def _replace_null_values(self, chunk: pd.DataFrame) -> pd.DataFrame:
        """
        Replaces null values in Latitude, Longitude, Easting, and Northing with 0.0 or 0.

        :param chunk: pd.DataFrame of the current chunk
        :return: pd.DataFrame with null values replaced
        """
        return chunk.fillna({
            'Latitude': 0.0,
            'Longitude': 0.0,
            'Easting': 0,
            'Northing': 0,
            'CommonName': 'Unknown'
        })

    def _process_and_insert_rows(self, chunk: pd.DataFrame) -> None:
        """
        Processes each row in the chunk and inserts valid records into the database.

        :param chunk: pd.DataFrame of the current chunk
        :return: None
        """
        for _, row in chunk.iterrows():
            if row['Status'] == 'inactive': # skip inactive stops
                continue
            elif row['Easting'] == 7 and row['Northing'] == 0: # 7 and 0 are used as placeholders for missing values
                continue

            record = {
                'ATCOCode': row['ATCOCode'],
                'Latitude': row['Latitude'],
                'Longitude': row['Longitude'],
                'Easting': row['Easting'],
                'Northing': row['Northing'],
                'CommonName': row['CommonName']
            }

            self.handler.add_record(
                table_str=config.STOP_POINTS_TABLE_NAME,
                attributes_dict=record
            )
            print("Stop Info Retriever: Inserting stop '{}'".format(record['ATCOCode']))

    def _clear_temp_files(self) -> None:
        """
        Clears temporary files used during the process.

        :return: None
        """
        if os.path.exists(self.__bus_stop_point_file_name):
            os.remove(self.__bus_stop_point_file_name)
            print(f'Temporary file {self.__bus_stop_point_file_name} removed.')


if __name__ ==  '__main__':
    handler = StopsInfoRetriever()
    print('-'*30)
    print('Normal Data')
    print(handler.get_lat_long_from_atco_code(atco_code='010000012'))
    print(handler.get_stop_name_by_atco_code(atco_code='010000012'))
    print()


    print('-'*30)
    print('Boundary Data')
    print(handler.get_lat_long_from_atco_code(atco_code='9400ZZWWWEL1'))
    print(handler.get_stop_name_by_atco_code(atco_code='9400ZZWWWEL1'))
    print()

    print('-'*30)
    print('Erroneous Data')
    print(handler.get_lat_long_from_atco_code(atco_code='invalid'))
    print(handler.get_stop_name_by_atco_code(atco_code='invalid'))
    print()
