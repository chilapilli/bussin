from api_endpoints.Location_Service import GeoNapTAN_Locations
import api_endpoints.api_client, config
from parser import parser
from os import remove

class Regionality(GeoNapTAN_Locations.NaPTAN_Locations):
    """

    Handles the creation and maintenance of the regionality tables
    Calls NaPTAN APIs to obtain up to date files for regionality data
    Updates the regionality table with the latest data if necessary
    Makes database queries to retrieve regionality data

    """

    update_interval_days_int: int = config.DB_REGIONALITY_INFO_TABLE_UPDATE_INTERVAL_INT_IN_DAYS  # update interval in days, loaded from .env file
    table_name_str: str = 'regionality_info'  # name of the table in the database
    attribute_sql_datatypes_dict = {  # data types of all columns in the table

        'AdministrativeAreaCode': 'INT PRIMARY KEY',
        'AtcoAreaCode': 'INT',
        'ShortName': 'VARCHAR(100)',
        'Name': 'VARCHAR(100)'

    }

    # temporary name for the file downloaded from the API for processing
    # will be removed after processing to conserve memory
    source_file_path_str = 'regionality.info.xml'

    def __init__(self) -> None:

        """

        Creates database cursor, updates tables if necessary
        Checks if all variables required in the parent class are defined,

                required_vars = {
                    'update_interval_days_int': int,
                    'table_name_str': str,
                    'attribute_sql_datatypes_dict': dict,
                    'source_file_path_str': str
                }

        """

        super().__init__()
        self.check_class_vars()  # checks if all required variables are defined in the parent class

    def download_source_file(self) -> None:

        """

        Downloads the regionality file from the NaPTAN API

        :return: None
        """

        # Initialize API client with the base URL
        api_client_instance = api_endpoints.api_client.APIClient(
            base_url=config.NAPTAN_BASE_URL)  # loads url from .env file

        # Download locality file
        try:
            print(f'API Endpoints/ Regionality: Initiating regionality file download...')
            api_client_instance.download_file(endpoint=config.NAPTAN_REGIONALITY_ENDPOINT,
                                              file_path=self.source_file_path_str)

        except Exception as e:
            print(f"API Endpoints/ Regionality: An error occurred during file retrieval: {e}")

    def _insert_records_into_database(self) -> None:

        """

        Parses downloaded XML file and inserts the records into the database

        :return: None
        """

        self._create_table_if_not_exists()  # first check if table with name table_name_str exists, if not create it

        handler = parser.Parser(file_name=self.source_file_path_str).parser()  # get the correct parser type
        element_list = handler.extract_by_tag(
            tag='AdministrativeArea'
        )
        outList = handler.render_elements(element_list=element_list)

        for row in outList:  # outList is a list of dictionaries, each dictionary is a row in the table
            write_to_database_dict = {  # Keys MUST match column names in the table

                'AdministrativeAreaCode': row['AdministrativeAreaCode'],
                'AtcoAreaCode': row['AtcoAreaCode'],
                'ShortName': row['ShortName'],
                'Name': row['Name']
            }

            # replace empty strings with None
            write_to_database_dict = {key: (None if value in ['', None] else value) for key, value in
                                      write_to_database_dict.items()}

            # write to database
            self.db_cursor.add_record(table_str=self.table_name_str, attributes_dict=write_to_database_dict)
            print(f"API Endpoints/ Regionality: Updated record - Regionality Name {write_to_database_dict['Name']}")

        print(f'API Endpoints/ Regionality: All records updated. Regionality file removed.')
        remove(self.source_file_path_str)  # removes locality.csv to conserve memory

    def get_record_by_adminCode(self, adminCode: int) -> dict:

        """

        Returns a dictionary of the regionality record stored in database based on the adminCode

        :param adminCode: integer value of the adminCode, found in https://naptan.api.dft.gov.uk/swagger/index.html (locality info)
        :return: dictionary of all records, keys are column names, values are column values
        """
        try:
            adminCode = int(
                adminCode)  # convert to integer if not already integer, use camal case if source file is camal case, prevents inconsistencies

        except ValueError:
            print('API Endpoints/ Regionality: adminCode must be an integer')
            return [{'AdministrativeAreaCode': None,
                    'AtcoAreaCode': None,
                    'ShortName': None,
                    'Name': None}]

        region_record = self.get_records_by_attributes(attribute_dict={
            'AdministrativeAreaCode': adminCode
        })
        return region_record

if __name__ == '__main__':
    handler = Regionality()
    record = handler.get_record_by_adminCode(adminCode='69')
    boundary_record = handler.get_record_by_adminCode(adminCode='153')
    erroneous_record = handler.get_record_by_adminCode(adminCode='test')

    print('-'*30)
    print('NORMAL DATA')
    print(record, '\n')
    print('-'*30)
    print('BOUNDARY DATA')
    print(boundary_record, '\n')
    print('-'*30)
    print('Erroneous Data')
    print(erroneous_record)
