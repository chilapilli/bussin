# Responsible for calling OBDS api -> return a list of dictionaries for user to select from -> done
# After user selection -> module called again to downlaod id by file -> done
# Acceptance criteria -> downloads file by url, unzipped -> passed to microservice to determine the correspodning file
# Input parameters -> (1) AtcoCode (2) operator_noc (optional)
import os.path
import requests, config
import api_endpoints.api_client


class TimetableServices:
    """
    Low Level Module --> will be called by Microservice to retrieve datasets & download dataset files from OBDS API
    (1) Handles API calls to OBDS/ DFT to retrieve dataset info by EITHER dataset ID OR operator_noc and atco_code
    (2) Downloads dataset files by dataset ID or URL -> handles zip files and xml files automatically

    Note this module does not return any datasets that are not BODS compliant, as the data is not parsable -> can be changed at self.default_params_dict
    """

    def __init__(self) -> None:
        """
        Assigns the name of the temporary timetable file to be downloaded
        """
        self.default_params_dict = {
            'bodsCompliance': 'true',  # ensure returned datasets are in a parsable format -> DO NOT EDIT
            'api_key': config.OBDS_API_KEY,
            'limit': 9999
        }

    def retrieve_datasets_info_by_noc_and_operator(self,
                                                   atco_code: int = None,
                                                   operator_noc: str = None) -> list:
        """
        Calls the OBDS API to retrieve the datasets by atcoCode and operator_noc

        :param atco_code: local area code, can be found in the Location Service (if operator_noc is supplied, this can be left empty)
        :param operator_noc: noc code for bus operator (if atcoCode is supplied, this can be left empty)
        :return: dictionary of datasets, passed to __extract_info_to_list to extract the relevant information
        """
        if not self.__at_least_one_parameter_is_supplied(atco_code, operator_noc):
            print('Api_Endpoints/ TimetableService: No values supplied for operator_noc and atco_code')
            return []  # returns empty list for consistency

        params_dict = {
            'adminArea': atco_code,
            'noc': operator_noc.upper() if operator_noc is not None else None
        }
        params_dict.update(self.default_params_dict)
        params_dict = {key: value for key, value in params_dict.items() if params_dict[key] is not None}

        bods_handler = api_endpoints.api_client.APIClient(base_url=config.OBDS_BASE_URL)
        response: requests.Response = bods_handler.get(
            endpoint=config.OBDS_TIMETABLE_ENDPOINT_BY_QUERY,
            params=params_dict
        )

        try:  # convert response to json, use try in case response raises an error
            datasets_json = response.json()
            return self.__extract_info_to_list(datasets_json=datasets_json,
                                               cols_list=['id', 'operatorName', 'noc',
                                                          'lines', 'url', 'extension',
                                                          'modified'],  # columns we want to extract
                                               multiple_datasets=True)  # as multiple datasets are returned when queries are made by atco_code and operator_noc
        except Exception as e:
            print(f'Api_Endpoints/TimetableServiceEndPoint: Error with converting timetable datasets to json: {e}')
            return []

    def retrieve_datasets_info_by_dataset_id(self, dataset_id: str) -> list:
        """
        Downloads the dataset by dataset_id
        First goes out to OBDS to get the extension of the file, then goes to DFT to actually the file with a boiler plate URL

        :param dataset_id: Dataset ID
        :return: List of all file name of the downloaded dataset -> to be passed to the microservice to determine the corresponding file
        """

        handler = api_endpoints.api_client.APIClient(base_url=config.OBDS_BASE_URL)
        response = handler.get(
            # reference can be found at https://data.bus-data.dft.gov.uk/guidance/requirements/?section=api
            endpoint=f'{config.OBDS_TIMETABLE_ENDPOINT_BY_DATASET_ID}{dataset_id}', stream=True,
            params=self.default_params_dict
        )

        try:
            datasets_json = response.json()
            return self.__extract_info_to_list(datasets_json=datasets_json,
                                               cols_list=['id', 'operatorName', 'noc', 'lines',
                                                          'url', 'extension', 'modified'],
                                               # attribute names returned in the Json response
                                               multiple_datasets=False)  # as only one dataset is returned when queries are b=made by dataset id)
        except Exception as e:
            print(f'Api_Endpoints/TimetableServiceEndPoint: Error with converting timetable datasets to json: {e}')
            return []

    def download_datasets_by_id(self, dataset_id: str) -> list:
        """
        Downloads the dataset by dataset_id

        :param dataset_id: Dataset ID
        :return: List of all file names in the downloaded dataset -> to be passed to the microservice to determine the corresponding file
        """
        # first check the extension with api call
        extension: str = self.__get_extension_by_dataset_id(dataset_id=dataset_id)
        if not extension: return []

        dataset_url = f'{config.DFT_BASE_URL}{config.DFT_TIMETABLE_BY_DATA_SET_ID_ENDPOINT}{dataset_id}/download/'
        print(
            f'Api_Endpoints/TimetableServiceEndPoint: Downloading dataset from {dataset_url} with extension {extension}')

        return self.download_datasets_by_url(dataset_url=dataset_url, extension=extension)  # downloads the one file

    def download_datasets_by_url(self, dataset_url: str, extension: str) -> list:
        """
        Downloads the dataset by dataset_url
        Returns a list of file names, as well as downloads files to load directory
            > file name (if only one file is returned): self.file_name_without_extension.xml
            > directory name (if multiple files are returned): self.file_name_without_extension
        Automatically chooses right subroutine in api_client to handle both unzipped and zipped files

        :param dataset_url: Dataset URL, will be split into base and endpoint
        :return: list of all file names of the specified dataset
        """
        base_url = ''.join(dataset_url.split('/download/')[
                           :-1])  # use [0:-1] in case there are multiple instance of '/download/' in the url, which shouldn't normally happen
        dataset_url_endpoint = '/download/'  # needed as APICLient requires endpoint on calling .get() method
        handler = api_endpoints.api_client.APIClient(base_url=base_url)

        try:
            if extension == 'xml':  # if the file is not zipped
                file_name = f'temp_bus_timetable_file.{extension}'
                download_dir = os.path.join(os.getcwd(),
                                            config.DIRECTORY_NAME_FOR_TEMPORARY_FILES_CONTAINING_BUS_TIMETABLES)
                os.makedirs(download_dir, exist_ok=True)  # create directory if it doesn't exist

                if handler.download_file(endpoint=dataset_url_endpoint, params=None, file_path=os.path.join(
                        download_dir, file_name)):
                    print(
                        f'Api_Endpoints/TimetableServiceEndPoint: Downloaded dataset from {dataset_url} as {file_name}')
                    return [file_name]  # put into a list for consistency

            elif extension == 'zip':  # if same datasets contain multiple lines, a file is returned for each bus line, zipped
                file_names_list: list = handler.download_and_extract_zip(endpoint=dataset_url_endpoint,
                                                                         file_path_without_zip_extension=config.DIRECTORY_NAME_FOR_TEMPORARY_FILES_CONTAINING_BUS_TIMETABLES,
                                                                         params=None)  # handles zipped files
                if file_names_list:  # handler.download_and_extract_zip returns None if an error occurs
                    print(
                        f'Api_Endpoints/TimetableServiceEndPoint: Downloaded dataset from {dataset_url} as {file_names_list}')
                    return file_names_list  # return list of file names

            else:
                print('Microservice/Timetable_Service: Unknown extension/ no extension detected - {extension}')

        except Exception as e:
            print(f'Api_Endpoints/TimetableServiceEndPoint: Error with downloading dataset: {e}')

        return []  # returns empty list for consistency

    def __get_extension_by_dataset_id(self, dataset_id: str) -> str:
        """
        Retrieves the file extension for a given dataset ID.

        :param dataset_id: Dataset ID.
        :return: File extension as a string.
        """
        handler = api_endpoints.api_client.APIClient(base_url=config.OBDS_BASE_URL)
        endpoint = f"{config.OBDS_TIMETABLE_ENDPOINT_BY_DATASET_ID}{dataset_id}"
        response = handler.get(endpoint=endpoint, params=self.default_params_dict)

        try:
            return response.json()['extension']
        except Exception as e:
            print(f'Api_Endpoints/TimetableServiceEndPoint: No extension found: {e}, dataset_id: {dataset_id}')
            return ''

    def __extract_info_to_list(self, datasets_json: dict,
                               cols_list: list,
                               multiple_datasets: bool) -> list:
        """
        Extracts specified columns from the datasets JSON.

        :param datasets_json: JSON response from the API.
        :param cols_list: List of columns to extract.
        :param multiple_datasets: Boolean indicating if multiple datasets are expected.
        :return: List of dictionaries with extracted information.
        """
        if multiple_datasets:  # when API call retrieves datasets
            dataset_list = datasets_json.get('results', [])
            if not dataset_list:
                print('Api_Endpoints/TimetableServiceEndPoint: No datasets found')
                return []

        else:  # when API call retrieves dataset by dataset_id -> only gives one single dataset
            dataset_list = [datasets_json]  # need to conform to type list

        return [{col: dataset.get(col) for col in cols_list} for dataset in dataset_list]

    def __at_least_one_parameter_is_supplied(self, *args, **kwargs) -> bool:
        """
        Checks if at least one parameter is supplied

        :param args: positional arguments
        :param kwargs: keyword arguments
        :return: True if at least one parameter is supplied, False otherwise
        """
        for arg in args:  # if any of the positional arguments are not None
            if arg is not None: return True
        for key, value in kwargs.items():  # if any of the keyword arguments are not None
            if value is not None: return True
        return False  # if both check fail -> return False (i.e., all parameters are None)


if __name__ == '__main__':

    ### RETRIEVING DATASETS INFO BY NOC AND OPERATOR ##

    # test code for normal data
    print('-'*30)
    print('NORMAL DATA')
    handler = TimetableServices()
    local_datasets_info = handler.retrieve_datasets_info_by_noc_and_operator(
        atco_code=210,
        operator_noc='SULV')
    print(local_datasets_info)

    print('-------------------------------------------------')

    # test code for erroneous data
    print('ERRONEOUS DATA')
    local_datasets_info = handler.retrieve_datasets_info_by_noc_and_operator(
        atco_code=None,
        operator_noc='Test')
    print(local_datasets_info)

    ### RETRIEVING DATASETS INFO BY DATASET ID ##

    # test code for normal data (ZIPPED)
    handler = TimetableServices()
    print(handler.download_datasets_by_id(
        dataset_id='2648'))
    print('-'*30)


    # test code for erroneous data
    handler = TimetableServices()
    print(handler.download_datasets_by_id(
        dataset_id='invalid'))

    print('-'*30)
