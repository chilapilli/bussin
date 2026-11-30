from pandas import isna
from os import remove
import parser.parser  # import locally to prevent circular importing
from api_endpoints.Location_Service import GeoNapTAN_Locations
from api_endpoints import api_client
import config


class Locality(GeoNapTAN_Locations.NaPTAN_Locations):
    """

    API Endpoint to get locality info from NaPTAN API
    Handles Creation and Maintenance of locality_info table

    """

    update_interval_days_int: int = config.DB_LOCALITY_INFO_TABLE_UPDATE_INTERVAL_INT_IN_DAYS
    table_name_str: str = 'locality_info'
    source_file_path_str: str = 'locality_info.csv'
    attribute_sql_datatypes_dict: dict = {

        'NptgLocalityCode': 'CHAR(8) PRIMARY KEY',
        'LocalityName': 'VARCHAR(100)',
        'QualiferName': 'VARCHAR(100)',
        'Easting': 'INT',
        'Northing': 'INT',
        'AdminCode': 'INT',
        'FOREIGN KEY (AdminCode)': 'REFERENCES regionality_info(AdministrativeAreaCode) ON DELETE CASCADE' # cascade first if adminCode is deleted in regionality
        # needed as regionality is one to many to locality -> but when we use the databases, we
        # first gets locality info from locality table and then use the adminCode to get regionality info from regionality table
        # so when regionality updates, we first delete locality's adminCode
        # after finish updating, the whole locality table will be reupdated so everything would be fine
    }

    def __init__(self) -> None:

        super().__init__()
        self.check_class_vars()

    def download_source_file(self) -> None:

        """

        Calls NaPTAN API to fetch locality csv info after checking for updates
        Does not execute if self.update_locality_activater() is set to return False (indicating no update is required)

        :return: None
        :raise Exception: report for exceptions during file retrival

        """

        # Initialize API client with the base URL
        api_client_instance = api_client.APIClient(base_url=config.NAPTAN_BASE_URL)  # loads url from .env file

        # Download locality file
        try:
            print(f'API Endpoints/ Locality: Initiating locality file download...')
            api_client_instance.download_file(endpoint=config.NAPTAN_LOCALITY_ENDPOINT,
                                              file_path=self.source_file_path_str)

        except Exception as e:
            print(f"API Endpoints/ Locality: An error occurred during file retrieval: {e}")

    def _insert_records_into_database(self) -> None:

        """
            Parses and writes all records from the API call to the database.
            Must be implemented in inheriting classes.
        """

        self._create_table_if_not_exists()  # creates locality table if not exist

        handler = parser.parser.Parser(file_name=self.source_file_path_str).parser()  # get the correct parser type

        for index, row in handler.dataframe.iterrows():  # iterates through data frame to extract relevant info

            write_to_database_dict = {

                # keys must match column names in the locality_info table in the Bussin database

                'NptgLocalityCode': row['NptgLocalityCode'],
                'LocalityName': row['LocalityName'],
                'QualiferName': row['QualifierName'],
                'Easting': row['Easting'],
                'Northing': row['Northing'],
                'AdminCode': row['AdministrativeAreaCode']

            }

            # replaces nan values by None
            write_to_database_dict = {key: (None if isna(value) else value) for key, value in
                                      write_to_database_dict.items()}

            # write to database
            self.db_cursor.add_record(table_str=self.table_name_str, attributes_dict=write_to_database_dict)
            print(f"API Endpoints/ Locality: Updated record - Locality Name {write_to_database_dict['LocalityName']}")

        print(f'API Endpoints/ Locality: All records updated. Locality file removed.')
        remove(self.source_file_path_str)  # removes locality.csv to conserve memory

    def extract_eastings_northings(self) -> list:

        """

        Extracts the entire 'Easting' and 'Northing' row

        :return easting_northing_row: list in format [[Easting, Northing]...]
        """
        easting_northing_rows = self.get_column_values_from_table(

            columns_to_extract_list=['Easting', 'Northing'],
            columns_to_sort_by_dict={'Easting': 'ASC', 'Northing': 'ASC'}

        )

        return easting_northing_rows

    def return_locality_info_with_coordinates(self, easting_northing_dict: dict) -> list:

        """

        Returns a dictionary containing all stored information regarding a locality based on specific Easting/Northing coordinate present in the database
        Used to retrieve adminCode by microservice/locality, which determines the adminCode based on a pair of coordinates

        :param easting_northing_dict: dictionary containing
                {"Easting": 000000,
                    "Northing": 000000}
                - column name MUST match exactly

        :return locality_dict: a dictionary with keys being the name of columns in database table
        """

        locality_dict: list = self.get_records_by_attributes(

            attribute_dict=easting_northing_dict

        )

        return locality_dict


if __name__  == '__main__':
    # test code for normal data
    print('\n Normal Data')
    print('-'*30)
    normal_handler = Locality().return_locality_info_with_coordinates(
        easting_northing_dict={'Easting': 504370, 'Northing': 248740})
    print(normal_handler)

    # test code for erroneous data
    print('\n Erroneous Data')
    print('-'*30)
    erroneous_handler = Locality().return_locality_info_with_coordinates(
            easting_northing_dict={'Easting': 'test', 'Northing': 'test'})
    print(erroneous_handler)
