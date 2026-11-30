from typing import List, Dict, Optional
from os import remove
from datetime import datetime
from abc import ABC, abstractmethod
from database_interactions import db_connector
import config
from utils.type_checker import _is_internet_available


class NaPTAN_Locations(ABC):
    """
    Interface for Locality operations.
    Inheriting classes must implement the specified class variables and methods.
    """

    update_interval_days_int: int = None
    table_name_str: str = None
    source_file_path_str: str = None
    attribute_sql_datatypes_dict: dict = None

    @classmethod
    def check_class_vars(cls):
        """
        Enforce the implementation of the following class variables:

        """
        required_vars = {
            'update_interval_days_int': int,
            'table_name_str': str,
            'attribute_sql_datatypes_dict': dict,
            'source_file_path_str': str
        }

        for var_name, var_type in required_vars.items():
            value = getattr(cls, var_name, None)
            if value is None:
                raise NotImplementedError(f"{var_name} must be defined in {cls.__name__}")
            if not isinstance(value, var_type):
                raise TypeError(f"{var_name} in {cls.__name__} must be of type {var_type.__name__}")

    def __init__(self) -> None:
        """
        Automatically handles database updates and creates a database cursor.
        """

        self.db_cursor = db_connector.DB(db_name=config.DB_NAME)
        self.update_if_needed_and_download_source_file()  # download the source file the inheriting class processes
        self.update_if_needed_and_write_source_file_to_database()

    def update_if_needed_and_download_source_file(self):

        if not self.should_update():
            return None  # breaks out of subroutine if no re-calling API to get new data is needed

        else:
            self.download_source_file()

    @abstractmethod
    def download_source_file(self) -> None:

        """
        Calls relevant API to download source file info
        This method must be implemented in inheriting classes.
        """
        pass

    def _is_network_available(self) -> bool:

        """
        Determines if an update is required based on network conditions and previous update date.
        This method checks if the internet connection is stable and if an update is required based on the last update date.

        :return: bool - Indicates whether an update is needed.
        """

        # Check if the internet connection is available
        internet_available = _is_internet_available() # use module in utils

        if not internet_available:
            print("API Endpoints/ Locality: No internet connection. Cannot check for updates.")
            return False

        return True

    def _table_expired(self) -> bool:

        days_apart = self._get_days_since_last_update()

        if days_apart > self.update_interval_days_int:
            print('GeoNapTAN Locations: Table is expired. Initiating Update.')
            return True  # as updated too long ago

        else:
            print('GeoNapTAN Locations: Table is up to date.')
            return False

    def _get_days_since_last_update(self) -> float:

        """

            Retrieve the number of days since the last update to the table.

            :return days_apart: integer specifying date from today to the previous day the table is updated, rounded up
        """

        now_date = datetime.now()
        latest_update_date = self.db_cursor.get_write_timestamp(table_str=self.table_name_str)

        if latest_update_date is None:
            return float('inf')  # table has never been written to (i.e., does not exist), so it is always due an update

        delta = now_date - latest_update_date
        print('GeoNapTAN_Locations: Table has been updated', delta.days, 'days ago.')
        days_apart = delta.days + (1 if delta.seconds > 0 else 0)
        return days_apart

    def should_update(self) -> bool:

        if self._table_expired(): # if table is expired, check if network is available
            if self._is_network_available(): # if network is available, return True to update
                return True
        return False
        # return (self._is_network_available()) and (self._table_expired())

    def _create_table_if_not_exists(self) -> None:

        """

        Check if a table is present in the database
        Creates the table with a particular signature if not present

        :return: None
        """
        self.db_cursor.create_table(table_str=self.table_name_str,
                                    attributes_types_dict=self.attribute_sql_datatypes_dict)

    def _delete_source_file(self) -> None:

        """

        Deletes temporary source file stored to conserve memory

        :return: None
        """

        remove(path=self.source_file_path_str)  # uses remove() in the os module

    def update_if_needed_and_write_source_file_to_database(self):

        if self.should_update():

            self._delete_existing_table()
            self._insert_records_into_database()

    def _delete_existing_table(self) -> None:

            """
            Deletes existing table to make way for new data
            If no deletion made, existing tables contains duplicated data
            """

            self.db_cursor.delete_table(table_str=self.table_name_str)


    @abstractmethod
    def _insert_records_into_database(self) -> None:
        """
        Parses and writes all records from the API call to the database.
        Must be implemented in inheriting classes.
        """
        pass

    def get_column_values_from_table(
            self,
            columns_to_extract_list: Optional[List[str]] = None,
            columns_to_sort_by_dict: Optional[Dict[str, str]] = None
    ) -> List[List[str]]:

        """
        Extracts column values in columns_to_extract_list of all rows

        :return: list in format [[columnValue, columnValue...]...]
        """
        output_rows = self.db_cursor.get_rows_by_condition(
            table_str=self.table_name_str,
            col_list=columns_to_extract_list,
            sort_by_dict=columns_to_sort_by_dict
        )

        return output_rows

    def get_records_by_attributes(self, attribute_dict: dict) -> list:
        """
        Returns all stored information regarding a locality based on specific Easting/Northing coordinates.
        Must be implemented in inheriting classes.
        """

        output_dict: object = self.db_cursor.get_rows_by_condition(
            table_str=self.table_name_str,
            condition_dict=attribute_dict  # match by conditions in the parameter
        )

        return output_dict
