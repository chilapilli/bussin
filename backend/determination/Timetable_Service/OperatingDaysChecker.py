from datetime import datetime, timedelta
from api_endpoints import api_client
from database_interactions import db_connector
from utils import type_checker
from typing import List, AnyStr
import config

class OperatingDaysChecker:
    """
    Class determines today is a given holiday or operating day
    Do so by looking up database tables that contain the list of public holidays and operating days
    """

    def __init__(self, date: datetime) -> None:

        """

        Establishes connection to host and connects to database table
        Creates database table if it doesn't already exist

        """

        self.date = date

        # definitions for the holiday table
        self.__holiday_table_name = 'holiday_info'
        self.__holiday_table_holiday_name_column_name = 'holiday_name'
        self.__holiday_table_description_column_name = 'description'
        self.__holiday_table_attributes_dict = {
            self.__holiday_table_holiday_name_column_name: 'VARCHAR (80) PRIMARY KEY',
            self.__holiday_table_description_column_name: 'VARCHAR (120)'
        }

        # definitions for the holiday dates table
        self.__holiday_dates_table_name = 'dates_of_holiday_info'
        self.__holiday_dates_table_date_id_column_name = 'date_id'
        self.__holiday_dates_table_date_column_name = 'date'
        self.__holiday_dates_table_attributes_dict = {
            self.__holiday_dates_table_date_column_name: 'DATE NOT NULL',
            self.__holiday_dates_table_date_id_column_name: 'INT PRIMARY KEY AUTO_INCREMENT'
        }

        # definitions for the holiday dates link table
        self.__holiday_dates_link_table_name = 'holiday_dates_of_holiday_link'
        self.__holiday_dates_link_table_date_id_column_name = 'date_id'
        self.__holiday_dates_link_table_holiday_name_column_name = 'holiday_name'
        self.__holiday_dates_link_table_attributes_dict = {
            self.__holiday_dates_link_table_date_id_column_name: 'INT',
            self.__holiday_dates_link_table_holiday_name_column_name: 'VARCHAR(80)'
        }
        self.__holiday_dates_link_table_additional_sql_clause = f"PRIMARY KEY(date_id, {self.__holiday_dates_link_table_holiday_name_column_name}), " \
                                                                f"FOREIGN KEY ({self.__holiday_dates_link_table_date_id_column_name}) " \
                                                                f"REFERENCES {self.__holiday_dates_table_name}({self.__holiday_dates_table_date_id_column_name}) ON DELETE CASCADE, " \
                                                                f"FOREIGN KEY ({self.__holiday_dates_link_table_holiday_name_column_name}) " \
                                                                f"REFERENCES {self.__holiday_table_name}({self.__holiday_table_holiday_name_column_name}) ON DELETE CASCADE"

        self.__create_table_if_not_exists()

    def operates_on_the_day(self, holiday_names_list: List[AnyStr], operating_day_list: List[AnyStr]) -> bool:

        """
        Determines if the service operates on the day given in __init__
        :return: boolean of whether the service operates on the day
        """

        is_not_public_holiday = self.is_not_public_holiday(holiday_names_list=holiday_names_list)
        is_operating_day = self.is_operating_day(operating_day_list=operating_day_list)

        return is_not_public_holiday and is_operating_day

    def is_not_public_holiday(self, holiday_names_list: List[AnyStr]) -> bool:

        """

        Public method -> determines if the date given in __init__ is a public holiday or not
        Automatically updates the database if required and fills it with parsed content from the Gov.UK API

        :param holiday_names_list: list of string representation of public holidays
        :return: boolean of whether the date is in the list of public holidays
        """

        if self.__is_update_required(): self.__get_holiday_updates()  # update the database if required

        """
        1. Normalize the dates so that we could match them to the database
        2. Call the database to get the dates of the holidays
        """

        # remove duplicates, normalize to the same format
        print(f'{holiday_names_list} is normalized to ', end = '')
        holiday_names_list = [OperatingDaysChecker.normalizing_holiday_name(day_name) for day_name in
                              list(set(holiday_names_list))]
        print(holiday_names_list)
        print('-' * 30)
        holiday_days_list = []

        for holiday_name in holiday_names_list:
            print('Extracting holiday dates for holiday', holiday_name)
            holiday_days: List[datetime] = self.__get_holiday_dates_from_database(
                holiday_name=holiday_name)  # returns a list of holidays as datetime objects
            print('Extracted holiday dates for holiday', holiday_name, ': ', holiday_days)
            holiday_days_list.extend(holiday_days)
            print('-' * 30)


        return self.date.date() not in holiday_days_list  # determine if the date is in the list of holidays

    def is_operating_day(self, operating_day_list: list) -> bool:

        """

        Checks if the date given in __init__ is amongst the given list of operating days (which is a list of strings)

        :param operating_day_list: list of days at which the service operates, e.g., ['Monday'] mean the service only operates on Mondays
        :return: boolean of whether today is an operating day
        """

        DAYS_OF_WEEK_LIST = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]

        if operating_day_list is None or operating_day_list == []: return False  # in case the list is empty, return False

        operating_day_list = [day.lower().lstrip().rstrip() for day in
                              operating_day_list]  # convert all to lowercase and strip spaces on left and right

        today_weekday_index = self.date.weekday()  # Get the weekday (0 = Monday, 1 = Tuesday, ..., 6 = Sunday)
        today_weekday_name = DAYS_OF_WEEK_LIST[today_weekday_index]  # get the name of the weekday

        if today_weekday_name in operating_day_list:
            return True
        else:
            return False

    def __get_holiday_dates_from_database(self, holiday_name: str) -> List[datetime]:

        """

        Retrieves the dates of a given holiday from the database

        :param holiday_name:
        :return: a list of the datetime.date objects of the holiday, or else an empty list
        """

        holiday_dates_list = []
        ends_with_eve = False  # needed as some holidays in TransXChange ends with 'eve' but the database does not have the 'eve' suffix
        # we still want to match the dates of the holidays that end with 'eve' -> so we add a day to all the retrieved dates

        if holiday_name.endswith('_eve'):
            holiday_name = holiday_name.removesuffix('_eve')
            ends_with_eve = True

        try:
            holiday_dates_list_of_dict = self.db_cursor.get_rows_by_sql_command(
                table_str=f'{self.__holiday_dates_table_name}, {self.__holiday_dates_link_table_name}',
                col_list=[
                    self.__holiday_dates_table_date_column_name],
                sql_where_clause=f"WHERE {self.__holiday_dates_table_name}.{self.__holiday_dates_table_date_id_column_name} "
                                 f"= {self.__holiday_dates_link_table_name}.{self.__holiday_dates_link_table_date_id_column_name} "
                                 f"AND {self.__holiday_dates_link_table_name}.{self.__holiday_dates_link_table_holiday_name_column_name} = '{holiday_name}'")

            holiday_dates_list = [dictionary['date'] for dictionary in holiday_dates_list_of_dict]
            # holiday_dates_list_of_dict is a list of dictionaries, e.g., [{'dates':datetime.date(2022,12,7)}, ...]

        except Exception:
            print('No corresponding holiday found in the database for',
                  holiday_name)  # pass here if the given holiday is not found in the database

        else:
            if ends_with_eve:  # if the holiday name ends with eve, we add one to each of the dates
                holiday_dates_list = [date + timedelta(days=1) for date in holiday_dates_list]
        return holiday_dates_list

    def __is_update_required(self) -> bool:

        """

        Checks if the database needs to be updated with the latest list of public holidays
        Returns True if the database does not contain any public holidays
        Returns True if the database does not contain any public holidays

        :return: boolean of whether the database needs to be updated
        """
        internet_available = type_checker._is_internet_available()
        if not internet_available: return False  # do not update if the internet is not available as we need to fetch the latest list of public holidays

        table_empty = self.__is_table_empty(table_name=self.__holiday_table_name) and self.__is_table_empty(
            table_name=self.__holiday_dates_table_name) and self.__is_table_empty(
            table_name=self.__holiday_dates_link_table_name)

        if table_empty: return True  # update if the tables are empty


        # do this check after checking if the tables are empty or else it will always return True if the tables don't exist/ is empty
        self.db_cursor_check = db_connector.DB(db_name=config.DB_NAME)
        timestamp = self.db_cursor_check.get_write_timestamp(table_str=self.__holiday_dates_link_table_name)

        if timestamp == None:
            print('No timestamp found for the last update of the holiday tables')
            return False # as it is written in the last thread
        updated_dates_ago = (datetime.now() - timestamp).days
        print(f'Holidays Tables: last updated {updated_dates_ago} days ago')
        return updated_dates_ago > config.DB_HOLIDAY_INFO_TABLE_UPDATE_INTERVAL_INT_IN_DAYS




    def __is_table_empty(self, table_name: str) -> bool:

        """

        Checks if the given table is empty by checking the number of rows in the table
        Uses the db_connector.DB class to interact with the database

        :param table_name: string represntation of the table name
        :return: boolean, True if the table is empty
        """

        self.db_cursor_check = db_connector.DB(db_name=config.DB_NAME)
        return self.db_cursor_check.is_table_empty(table_str=table_name)

    def __get_holiday_updates(self) -> None:

        """

        Calls Gov.UK API to fetch the latest list of public holidays
        Deletes the existing tables in the database and updates the database with the latest list of public holidays

        :return: None
        """

        holidays_json_list = self.__fetch_holiday_from_api()  # get list of holidays from the API
        holidays_dict = self.__parse_json(holidays_json_list=holidays_json_list)  # parse them to normalize the names
        self.__remove_tables_from_database()  # remove the existing tables
        self.__create_table_if_not_exists()  # create the tables again
        self.__write_json_to_database(holidays_dict=holidays_dict)  # write the new holidays to the new tables

    def __create_table_if_not_exists(self) -> None:

        """
        Creates the tables in the database if they do not already exist

        :return: None
        """

        # note we need a link table as one day can be multiple holidays
        #   (e..g, goodfriday and boxing day?) and one holiday can be on multiple days (e.g., christmas day in 2023 and 2024...)
        self.db_cursor = db_connector.DB(db_name=config.DB_NAME)

        self.db_cursor.create_table(table_str=self.__holiday_table_name,
                                    attributes_types_dict=self.__holiday_table_attributes_dict)  # holiday name table

        self.db_cursor.create_table(table_str=self.__holiday_dates_table_name,
                                    attributes_types_dict=self.__holiday_dates_table_attributes_dict)  # holiday dates table

        self.db_cursor.create_table(table_str=self.__holiday_dates_link_table_name,
                                    attributes_types_dict=self.__holiday_dates_link_table_attributes_dict,
                                    additional_SQL_clause=self.__holiday_dates_link_table_additional_sql_clause)  # link table

    def __fetch_holiday_from_api(self) -> dict:

        """

        Fetches the list of public holidays from the Gov.UK API

        :return: dictionary containing the list of public holidays
        """

        handler = api_client.APIClient(base_url=config.GOV_UK_API_BASE_URL)

        try:
            holiday_api_response = handler.get(endpoint=config.GOV_UK_HOLIDAYS_API_ENDPOINT)
            # as the app only serves England and Wales, only the events for England and Wales are retrieved
            return holiday_api_response.json()['england-and-wales']['events']
        except Exception:
            return []  # handler.get() already logs the underlying error

    def __parse_json(self, holidays_json_list: dict) -> dict:

        """

        Parses the list of public holidays from the Gov.UK API and returns a dictionary containing the holiday names as keys
        Alters some holiday names to match the TransXChange format

        :param holidays_json_list:
        :return:
        """

        parsed_holiday_dict = {}

        # Iterate through the list of holiday dictionaries
        for holiday in holidays_json_list:
            title = holiday['title']
            date = holiday['date']

            normalized_title = OperatingDaysChecker.normalizing_holiday_name(
                holiday_name=title)  # Normalize the title to use as a key in the dictionary

            # If the title is already a key in the dictionary, append the date to the list of dates
            if normalized_title in parsed_holiday_dict:
                parsed_holiday_dict[normalized_title].append(date)

            else:  # If the title is not a key, create a new key with the title and set the value to a list containing the date

                # Specifically handle the case for titles with elements enclosed in brackets -> creates 2 instances, one for the unbracketed name, another for the bracketed name
                if '(' in title and ')' in title:

                    base_title = title.split('(')[0].strip()  # the part before the brackets
                    bracketed_title = title.split('(')[1].strip(')')  # the part inside the brackets

                    normalized_base_title = OperatingDaysChecker.normalizing_holiday_name(
                        holiday_name=base_title)  # Normalize the base title
                    normalized_bracketed_title = OperatingDaysChecker.normalizing_holiday_name(
                        holiday_name=bracketed_title)  # Normalize the bracketed title

                    # Adds the part outside the bracket to the dictionary (if the key already exists, appends the date to the list)
                    if normalized_base_title in parsed_holiday_dict:
                        parsed_holiday_dict[normalized_base_title].append(date)
                    else:
                        parsed_holiday_dict[normalized_base_title] = [date]

                    # Add the part inside the bracket to the dictionary (if the key already exists, appends the date to the list)
                    if normalized_bracketed_title in parsed_holiday_dict:
                        parsed_holiday_dict[normalized_bracketed_title].append(date)
                    else:
                        parsed_holiday_dict[normalized_bracketed_title] = [date]

                else:  # If the title does not contain brackets, add the title to the dictionary as a new record
                    parsed_holiday_dict[normalized_title] = [date]

        return parsed_holiday_dict

    def __write_json_to_database(self, holidays_dict: dict) -> None:

        """

        Writes a dictionary containing the list of public holidays to the database
        Uses link tables to link the holiday names to the dates (as date to holiday name is a many-to-many relationship)

        :param holidays_dict: dictionary containing the list of public holidays,
                e.g., {'Christmas Day': ['2021-12-25', '2022-12-25'], 'Boxing Day': ['2021-12-26', '2022-12-26']}
        :return: None
        """

        for holiday_name, holiday_dates_list in holidays_dict.items():

            # populate the holiday table with the holiday name
            self.db_cursor.add_record(table_str=self.__holiday_table_name,
                                      attributes_dict={self.__holiday_table_holiday_name_column_name: holiday_name})

            # iterate through each holiday dates and populate both the dates table and the link table
            for date_str in holiday_dates_list:
                # first add record to the dates table
                self.db_cursor.add_record(table_str=self.__holiday_dates_table_name,
                                          attributes_dict={self.__holiday_dates_table_date_column_name: date_str})

                # note the date_id is auto-incremented
                date_id = self.db_cursor.get_last_insert_id(
                    table_str=self.__holiday_dates_table_name)  # Retrieve the auto-incremented ID of the inserted date

                # then populate the link table with the last indicies
                self.db_cursor.add_record(table_str=self.__holiday_dates_link_table_name,
                                          attributes_dict={
                                              self.__holiday_dates_link_table_date_id_column_name: date_id,
                                              self.__holiday_dates_link_table_holiday_name_column_name: holiday_name
                                          })
                print('Added record to database for holiday', holiday_name, 'on date', date_str, '.')

    def __remove_tables_from_database(self) -> None:

        """

        Removes all the associated tables from the database

        :return: None
        """

        self.db_cursor.delete_table(table_str=self.__holiday_dates_link_table_name)
        self.db_cursor.delete_table(table_str=self.__holiday_table_name)
        self.db_cursor.delete_table(table_str=self.__holiday_dates_table_name)

    @staticmethod
    def camel_case_to_normal_case(camel_case_str: str) -> str:

        """

        Converts a camel case string to a normal case string
        For string that are already in normal case, it returns the same string

        :param camel_case_str: a camel case string
        :return: an equivalent normal case string
        """

        words = []  # list to store each word in the original string
        for i, char in enumerate(camel_case_str):  # iterate through each character in the string
            if char.isupper() and i != 0:  # != 0 to avoid changing the first character
                words.append(' ')  # insert space before the uppercase character -> as it is the start of a new word
            words.append(char.lower())

        words = ''.join(words)  # join the list of characters to form a string
        words = ' '.join(words.split())  # Replace multiple spaces with a single space
        # -> this occurs if the original string is in normal
        # case and has words that start with uppercase characters
        return words

    @staticmethod
    def normalizing_holiday_name(holiday_name: str) -> str:

        """

        Standardizes all holiday names to the same format so that the holiday names can me matched to those retrieved from API calls.
        Needed as we need to establish correspondance between transXChange's given holiday names and Gov.UK's holiday names and they are often slightly different
        Applying the same procedures to both the holiday names from the API and the database ensures that they can be matched as they are under the same format

        :param holiday_name: string representation of the name of a public holiday
        :return: holiday_name in a standardized format
        """

        if OperatingDaysChecker.check_string_type(holiday_name) == False:
            return ''
            # only check empty string second because it uses .strip()
            # if the entry is not of string type then this throws an error
        elif OperatingDaysChecker.check_empty_string(holiday_name) == False:
            return ''

        if holiday_name.endswith('DayHoliday'):
            # sometimes the same xml gives both <ChristmasDay/ > and <ChristmasDayHoliday/ > but the database only has the latter (under id 'christmas_day')
            holiday_name = holiday_name.replace('DayHoliday', 'Day')

        # remove spaces for _, convert to lowercase, strip punctuations
        holiday_name = OperatingDaysChecker.camel_case_to_normal_case(camel_case_str=holiday_name)

        holiday_name = holiday_name.lstrip().rstrip().lower()  # strip spaces on left and right, convert to lowercase`
        allowed_special_characters = ['_', '(',
                                      ')']  # allowed special characters in the holiday name -> we aloow brackets as we later split the string by brackets

        holiday_name = ''.join(
            ['_' if character == ' ' else character for character in holiday_name])  # replace spaces with underscores
        holiday_name = ''.join(  # remove all characters that are not alphabets or the allowed special characters
            [character for character in holiday_name if character.isalpha() or character in allowed_special_characters])

        # remove the 'early_' and 'late_' prefixes, and the '_holiday' suffix -> these are prohibited in the TransXChange schema and therefore not allowed in the database
        holiday_name = holiday_name.removeprefix('early_').removeprefix('late_')
        holiday_name = holiday_name.removesuffix('_holiday').removesuffix('_not_scotland').removesuffix('_holiday')
        if holiday_name == 'spring_day': holiday_name = 'spring_bank'
        if holiday_name == 'may_day': holiday_name = 'may_bank'

        return holiday_name  # return the normalized holiday name

    @staticmethod
    def check_empty_string(entry: str) -> bool:
        """
        Checks if the given string is empty or not by finding the sum of the ascii values of the characters in the string
        :param entry: the entry/ data received to be checked
        :return: False if the string is empty
        """
        if sum(ord(character) for character in entry.strip()) == 0: # check for empty strings
            print(f"Input '{entry}' is an empty string")
            return False
        return True

    @staticmethod
    def check_string_type(entry):
        """
        Checks if the given entry is a string or not
        :param entry: the entry/ data to be checked
        :return: False if the entry is not a string
        """
        if not isinstance(entry, str): # check for non string inputs
            print(f"Input '{entry}' is not a string")
            return False
        return True


if __name__ == '__main__':

    # test code for erroneous holiday names into normal_case
    handler = OperatingDaysChecker(datetime.now())
    test_cases = [
        None, '', ' ',  100
    ]
    for day in test_cases:
        converted_day = handler.normalizing_holiday_name(day)
        print(day, ' ---> ', converted_day)


    # test code for standardising holiday names into normal_case
    handler = OperatingDaysChecker(datetime.now())
    test_cases = [
        'Christmas Day',
        'ChristmasDayHoliday',
        'christmas_day',
        'late_spring_bank_holiday',
        'early_spring_bank_holiday',
        'spring_bank_holiday',
        'SpringBank',
        'BoxingDayHoliday'
    ]
    for day in test_cases:
        converted_day = handler.normalizing_holiday_name(day)
        print('{:30} ---> {}'.format(day, converted_day))


    # test code for erroneous holidays string gets flagged from a given list of holidays
    handler = OperatingDaysChecker(
        datetime(2024,
                 12,
                 25))

    handler.operates_on_the_day(
        holiday_names_list=['My Birthday', 'D Day'],
        operating_day_list=['Monday', 'Tuesday',
                            'Wednesday', 'Thursday',
                            'Friday'])

    # test code for checking if a normal holiday string gets flagged from a given list of holidays
    handler = OperatingDaysChecker(
        datetime(2024,
                 12,
                 25))
    print(handler.operates_on_the_day(
        holiday_names_list=['Christmas Day',
                            'Boxing Day',
                            'spring bank holiday'],
        operating_day_list=['Monday', 'Tuesday',
                            'Wednesday', 'Thursday',
                            'Friday']))
