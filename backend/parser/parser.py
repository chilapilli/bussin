class Parser():
    """
    Automatically returns the appropriate parser to a file_path_without_zip_extension passed as argument
    """
    allowed_extensions = ['csv', 'json', 'xml']  # to be extended should new file types be allowed

    def __init__(self, file_name: str):
        self.file_name = file_name
        self.extension = self.strip_extension()

    def strip_extension(self) -> str | None:
        """
        Strips the extension of the file_name so that its type can be determined
        Raises TypeError if filetype is not permitted/ null value

        :return: file type
        """
        extension = self.file_name.split('.')[-1]  # splits filename_str by '.', the last chunk would be the extension
        extension = extension.lower() # just in case it is not in lowercase

        if extension not in Parser.allowed_extensions:
            print(f'File type {extension} not in allowed extensions: {Parser.allowed_extensions}.')
            return None

        else: return extension

    def parser(self):
        """

        Automatically returns the appropriate parser object to a file_path_without_zip_extension passed as argument

        :return: parser object, initialized with the file
        """

        if self.extension in ('csv', 'json'):  # tabular files are handled by the dataframe-backed parser

            from parser.parser_by_file_types import json_parser
            return json_parser.JSONParser(file_name=self.file_name)

        elif self.extension == 'xml':

            from parser.parser_by_file_types import xml_parser
            return xml_parser.XMLParser(file_name=self.file_name)

        else:
            print(f'Parser: Unknown extension: {self.extension} not in allowed extension {Parser.allowed_extensions}')
