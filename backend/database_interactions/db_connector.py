import mysql.connector
import config  # to load passwords in .env file

class DB:
    """
    handles database transactions, including reads and writes
    """

    def __init__(self, db_name: str) -> None:

        """
        connects to database, creates new database if database does not exist

        :param db_name: the name of database to be connected to
        """

        self.db_name = db_name
        self.connection = DB.connect()  # establishes connection to host
        self.db_obj = self.create_connect_to_database(self.db_name)  # creates database if not already exists
        self.db_cursor = self.db_obj.cursor()  # cursor object allows manipulating the database

    @staticmethod
    def __tuple_list_to_dict_list(col_list: list, tuple_list: list) -> list:

        """
        Reformat a list of tuples into dictionary
        Keys in dictionary are given by column names
        Allow other classes to parse it easily without using fixed indicies

        :param col_list: List of column names to be used as keys
        :param tuple_list: List of tuples, each tuple represents a row of data
        :return: List of dictionaries, where each dictionary corresponds to a row in `tuple_list`
        :raises ValueError: If the length of `col_list` does not match the length of tuples in `tuple_list`
        """

        # Check if all tuples in tuple_list have same length as col_list
        if any(len(row) != len(col_list) for row in tuple_list):
            raise ValueError("Length of tuples in tuple_list does not match length of col_list.")

        dict_list = [dict(zip(col_list, row)) for row in tuple_list]
        return dict_list

    @staticmethod
    def connect() -> mysql.connector.connection_cext.CMySQLConnection:

        """
        Establishes a connection to MySQL server

        :return: A MySQL connection object
        :raises mysql.connector.Error: if there's error connecting to MySQL server
        """

        try:
            db = mysql.connector.connect(
                host=config.DB_HOSTNAME,  # host name, user name, password loaded from .env file
                user=config.DB_USERNAME,
                password=config.DB_PASSWORD
            )
            return db  # returns mysql connection object

        except mysql.connector.Error as err:
            print(f"Error connecting to MySQL: {err}")
            raise

    def create_connect_to_database(self,
                                   db_name: str) \
            -> mysql.connector.connection_cext.CMySQLConnection:

        """
        Creates a new database if it doesn't already exist and connects to it

        :param db_name: name of the database to create and connect to
        :type db_name: name of database, string
        :return: The MySQL connection object connected to the specified database.
        :raises mysql.connector.Error: If there is an error creating or connecting to the database.
        """

        try:
            cursor = self.connection.cursor()  # Use the existing connection to MySQL server
            cursor.execute(f"CREATE DATABASE IF NOT EXISTS {db_name}")  # Create the database if it doesn't exist

            # Connect to the specific database
            self.connection.database = db_name
            return self.connection

        except mysql.connector.Error as err:
            print(f"SQL Connector: Error creating or connecting to database: {err}")
            raise

    def create_table(self, table_str: str,
                     attributes_types_dict: dict,
                     additional_SQL_clause: str = None
                     ) -> None:

        """
        Creates a table in the database.

        :param table_str: The name of the table to be created.
        :param attributes_types_dict: A dictionary where keys are column names and values are data types.
        """

        """
        e.g.,

            attributes = {
                'id': 'INT PRIMARY KEY AUTO_INCREMENT',
                'stopName': 'VARCHAR(100)',
                'adminArea': 'INT',
              }

            # Create a new table
            db.createTable('users', attributes)
        """

        try:
            # Column definitions
            columns = ', '.join([f"{column} {dtype}" for column, dtype in attributes_types_dict.items()])

            if additional_SQL_clause:
                sql_command = f"CREATE TABLE IF NOT EXISTS {table_str} ({columns}, {additional_SQL_clause})"

            else:
                sql_command = f"CREATE TABLE IF NOT EXISTS {table_str} ({columns})"

            self.db_cursor.execute(sql_command)
            print(f"DB Connector: Table {table_str} created.")


        except mysql.connector.Error as e:
            print(f"DB Connector: Error creating table: {e}, SQL: {sql_command}")

    def add_record(self, table_str: str, attributes_dict: dict) -> None:

        """
        Inserts new record into the specified table.

        :param table_str: Name of the table where the record will be inserted.
        :param attributes_dict: Dictionary where keys are column names and values are the data to be inserted into those columns.
        :raises mysql.connector.errors.IntegrityError: If there is an integrity error (e.g., a duplicate key error).
        :raises Exception: For any other unexpected errors during execution.
        """

        while self.db_cursor.nextset(): pass  # ensures all previous queries are executed

        try:
            columns = ', '.join(attributes_dict.keys())
            values = tuple(attributes_dict.values())
            sql_command = f"INSERT INTO {table_str} ({columns}) VALUES ({', '.join(['%s'] * len(attributes_dict))})"

            self.db_cursor.execute(sql_command, values)
            self.db_obj.commit()

        except mysql.connector.errors.IntegrityError as e:
            print(f"DB Connector: Integrity error: {e}")

        except Exception as e:
            print(f"DB Connector: Unexpected error: {e}, SQL: {sql_command}, values: {values}")

    def modify_record(self, table_str: str, attributes_dict: dict, where_conditions_dict: dict) -> None:

        """
        Modifies a record in the database table.

        :param table_str: The name of the table where the record will be modified.
        :param attributes_dict: A dictionary where keys are column names and values are the new values for those columns.
        :param where_conditions_dict: A dictionary where keys are column names and values are the conditions for the WHERE clause.

        :return: True if successful, False otherwise.
        """

        if not attributes_dict:
            raise ValueError("No attributes provided for update")

        columns = list(attributes_dict.keys())
        values = tuple(attributes_dict.values())

        set_clause = ', '.join(f"{column} = %s" for column in columns)

        where_clause = ' AND '.join(f"{key} = %s" for key in where_conditions_dict)
        where_conditions_values = tuple(where_conditions_dict.values())

        sql_command = f"UPDATE {table_str} SET {set_clause} WHERE {where_clause}"

        try:
            self.db_cursor.execute(sql_command, values + where_conditions_values)
            self.db_obj.commit()

        except mysql.connector.Error as e:
            print(
                f"DB Connector: Error modifying record: {e}, SQL: {sql_command}, values: {values}, where_conditions: {where_conditions_dict}")

    def delete_record(self, table_str: str, attributes_dict: dict) -> None:

        """
        Deletes a record from the database table.

        :param table_str: The name of the table where the record will be deleted.
        :param attributes_dict: A dictionary where keys are column names and values are the conditions for the WHERE clause.
        """

        where_clause = ' AND '.join(f"{key} = %s" for key in attributes_dict)
        values = tuple(attributes_dict.values())

        try:
            sql_command = f'DELETE FROM {table_str} WHERE {where_clause}'
            self.db_cursor.execute(sql_command, values)
            self.db_obj.commit()

        except mysql.connector.Error as e:
            print(f"DB Connector: Error deleting record: {e}, SQL: {sql_command}, values: {values}")

    def get_rows_by_condition(self, table_str: str,
                              col_list: list = None,
                              condition_dict: dict = None,
                              sort_by_dict: dict = None) -> list:

        """
       Extract specific columns from rows where the condition_column matches the condition_value.
      * condition_dict is an optional argument, leaving blank returns the entire table
      * sort_by_dict is an optional argument, leaving blank does not sort the values

       :param table_str: The name of the table to query.
       :param col_list: List of columns to extract.
       :param condition_dict: dictionary containing column name and expected column values
       :return: List of dictionary with the queried data.
       """

        try:

            if col_list == None:
                columns_str = '*'
            else:
                columns_str = ', '.join(col_list)

            if condition_dict == None:
                sql_command = f"SELECT {columns_str} FROM {table_str}"
                where_values = tuple()

            else:
                where_clause = ' AND '.join([f'{attribute} = %s' for attribute in condition_dict.keys()])
                where_values = tuple(condition_dict.values())
                sql_command = f"SELECT {columns_str} FROM {table_str} WHERE {where_clause}"

            if sort_by_dict != None:
                column_sort_sequences = [f'{col_name} {orientation.upper()}' for col_name, orientation in
                                         sort_by_dict.items()]
                sort_by_command = f" ORDER BY {', '.join(column_sort_sequences)}"
                sql_command += sort_by_command

            self.db_cursor.execute(sql_command, where_values)

            results = self.db_cursor.fetchall()

            column_names = [desc[0] for desc in self.db_cursor.description]  # Fetch column names
            result_dict = DB.__tuple_list_to_dict_list(col_list=column_names, tuple_list=results)

            return result_dict

        except mysql.connector.Error as e:
            print(f"DB Connector: Error extracting columns: {e}, SQL: {sql_command}, Values: {where_values}")
            return []

    def get_rows_by_sql_command(self, table_str: str,
                                col_list: list,
                                sql_where_clause: str,
                                sort_by_dict: dict = None) -> list:

        """
        Extract specify columns based on certain SQL commands
        ONLY the SQL WHERE clause has to be supplied

        :param table_str: name of the table as a string
        :param col_list: name of columns to be extracted
        :param sql_where_clause: conditions in the where clause as a string
        :return: list of dictionary, each corresponding to a row, column name as keys
        :raise ValueError: if number of columns in returned results doesn't match number of requested columns
                    - happens if certain rows are missing in the database
                    - returns empty list
        :raise mysql.connector.Error: if error happens during SQL parsing process
                    - returns empty list
        """
        try:

            sql_command = f"SELECT {', '.join(col_list)} FROM {table_str} WHERE "
            sql_command += sql_where_clause.strip().removeprefix('WHERE')  # in case keyword 'WHERE' is supplied

            if sort_by_dict != None:
                column_sort_sequences = [f'{col_name} {orientation.upper()}' for col_name, orientation in
                                         sort_by_dict.items()]
                sort_by_command = f" ORDER BY {', '.join(column_sort_sequences)}"
                sql_command += sort_by_command

            self.db_cursor.execute(sql_command)
            results = self.db_cursor.fetchall()

            # Check if the number of columns in col_list match number of columns in the result
            if len(col_list) != len(self.db_cursor.description):
                raise ValueError(
                    "The number of columns in col_list does not match the number of columns returned by the SQL command.")

            # Convert each row into a dictionary using col_list as keys
            results_dict = DB.__tuple_list_to_dict_list(col_list=col_list, tuple_list=results)

            return results_dict

        except mysql.connector.Error as e:
            print(f"DB Connector: Error executing SQL command: {e}")
            print(f"Erroneous SQL: {sql_command}")
            return []

        except ValueError as ve:
            print(f"Value Error: {ve}")
            return []

    def delete_table(self, table_str: str) -> None:
        """
        Deletes an entire table from the database.

        :param table_str: The name of the table to be deleted.
        :raises mysql.connector.Error: If there's an error deleting the table.
        """

        try:
            sql_command = f"DROP TABLE IF EXISTS {table_str}"  # delete database only if it is created
            self.db_cursor.execute(sql_command)
            self.db_obj.commit()
            print(f"Table {table_str} deleted.")

        except mysql.connector.Error as e:
            print(f"DB Connector: Error deleting table: {e}")
            print(f"Erroneous SQL: {sql_command}")
            # pass

    def get_last_insert_id(self, table_str: str):

        """
        Return the last inserted id in the table

        :param table_str: name of the table whose metadata is to be retrieved
        :return: id of the last inserted row
        """
        while self.db_cursor.nextset(): pass  # ensures all previous queries are executed

        sql_command = f"SELECT LAST_INSERT_ID() FROM {table_str}"
        self.db_cursor.execute(sql_command)
        return self.db_cursor.fetchone()[0]

    def get_write_timestamp(self, table_str: str) -> tuple | None:

        """

        Return write timestamp of database

        :param table_str: name of the table whose metadata is to be retrieved
        :return: datetime onject
        """
        sql_command = f"""
            SELECT UPDATE_TIME
            FROM  INFORMATION_SCHEMA.TABLES
            WHERE TABLE_SCHEMA = \'{self.connection.database}\'
            AND   TABLE_NAME   = \'{table_str}\'
            """

        self.db_cursor.execute(sql_command)
        latest_write_time = self.db_cursor.fetchone()

        if latest_write_time and latest_write_time[0] is not None:
            return latest_write_time[0]  # as latest_write_time is a tuple
        else:
            return None

    def is_table_empty(self, table_str: str) -> bool:
        """
        Checks if the specified table is empty.

        :param table_str: The name of the table to check.
        :return: True if the table is empty, False otherwise.
        """
        try:
            sql_command = f"SELECT COUNT(*) FROM {table_str}"
            self.db_cursor.execute(sql_command)
            result = self.db_cursor.fetchone()
            return result[0] == 0

        except mysql.connector.Error as e:
            print(f"DB Connector: Error checking if table is empty: {e}")
            print(f"SQL: {sql_command}")
            return False


if __name__ == '__main__':
    handler = DB(db_name=config.DB_NAME)
    print(config.STOP_POINTS_TABLE_NAME)
    timestamp = handler.get_write_timestamp(
        table_str=config.STOP_POINTS_TABLE_NAME
    )
    print(timestamp)
