from parser import parser_interface # relative import or other files in the same subdirectory can't be called
import pandas as pd

class JSONParser(parser_interface.ParserInterface):

    """

    Used to process CSV/JSON files (tabular data, loaded into a pandas DataFrame)

    """

    def __init__(self, file_name: str):

        """

        Creates dataframe from file

        :param file_name: name of file to be processed
        :raise FileNotFoundError: if file of name file_name is not found
        """
        self.type = 'json handler'

        self.dataframe = pd.DataFrame()

        try:
            if file_name.lower().endswith('.json'):
                self.dataframe = pd.read_json(file_name)
            else:
                self.dataframe = pd.read_csv(file_name)

        except FileNotFoundError:
            print(f"Error: File not found: {file_name}")

    def extract_by_tag(self, tag: str, element=None) -> list:
        """
        Returns all values in a column given by tag

        :param tag: the name of the tag whose content are to be extracted
        :param element: the scope from which the tag is searched, searches the whole table by default
        :return: a list of elements with a particular tag
        """
        column_required = self.dataframe[tag]  # Access the column as a Pandas Series
        return column_required.tolist()  # Convert Series to list

    def extract_by_tag_value(self, tag: str, value: str, parent_tag: str = None) -> dict:

        """

        Extract all records in a csv where the column value equals a coordinate_to_search_from

        :param tag: the column name
        :param value: the column coordinate_to_search_from value
        :param parent_tag: implemented due to interface, no functionality in this class
        :return: dictionary of the relevant record, with column names as keys
        """

        results = self.dataframe.loc[self.dataframe[tag] == value]
        return results.to_dict(orient='records')

    def render_elements(self):
        pass
