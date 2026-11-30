# get attributes regarding a local area
# find the nearest easting northing from coordinate

import datetime
import pickle

import config
import utils.LocationKDTree
from api_endpoints.Location_Service import locality

class getLocality:

    """
    Gets locality information from coordinate pair
    """

    def __init__(self) -> None:

        """
        Creates Locality handler to handle API Calls form apu_endpoints_localities
        Initializes self.data_points and self.tree to KD Tree Parsing
        """

        self.handler = locality.Locality() # composition from api_endpoint package
        self.data_points = None
        self.tree = None
        self.kdtree_binary_file = config.KD_TREE_FOR_ALL_LOCALITIES_FILE_NAME

    def get_up_to_date_kd_tree(self):
        """
        Retrieves the KD Tree if the stored version is up-to-date.
        If outdated or not available, recreates the KD Tree.

        :return: KDTree object
        """
        try:
            with open(file=self.kdtree_binary_file, mode='rb') as file:
                updated_date = pickle.load(file)
                data_points = pickle.load(file)  # Load data points
                kd_tree = pickle.load(file)  # Load KD Tree

                if updated_date is not None and updated_date + datetime.timedelta(
                        days=config.DB_LOCALITY_INFO_TABLE_UPDATE_INTERVAL_INT_IN_DAYS) >= datetime.date.today():
                    print('Locality Microservice: KD Tree is up to date. Loading from file...')
                    self.data_points = data_points  # Restore data points
                    self.tree = kd_tree  # Restore KD Tree
                    return kd_tree
                else:
                    print('Locality Microservice: KD Tree is outdated. Rebuilding KD Tree')

        except (FileNotFoundError, EOFError, pickle.UnpicklingError):  # If file not found or unpickling error
            print('Locality Microservice: No KD Tree file found or unpickling error. Rebuilding KD Tree')

        return self.build_and_store_kdtree()  # If file not found or unpickling error, rebuild KD Tree


    def build_and_store_kdtree(self) -> utils.LocationKDTree.KDTree:
        """
        Extracts all coordinates in database
        Creates KD Tree using converted numpy array
        Saves both the KD Tree and the data points for later use.

        :return: None
        """
        print('Locality Microservice: Extracting stored coordinates from database')

        coordinate_list = self.handler.extract_eastings_northings()  # extracts list of eastings and northings
        self.data_points = [(d['Easting'], d['Northing']) for d in coordinate_list
                            if d['Easting'] is not None and d['Northing'] is not None]
        print('Locality Microservice: Constructing KD Tree from extracted coordinates')
        self.tree = utils.LocationKDTree.KDTree(self.data_points)  # constructs KDTree

        print('Locality Microservice: Saving KD Tree as local binary file')
        with open(file=self.kdtree_binary_file, mode='wb') as file:
            pickle.dump(obj=datetime.date.today(), file=file)
            pickle.dump(obj=self.data_points, file=file)  # Save data points
            pickle.dump(obj=self.tree, file=file)  # Save KD Tree

        return self.tree


    def find_nearest_locality(self, point_to_find_nearest_coordinate_from: tuple) -> dict:

        """
        Finds the nearest locality to a given coordinate pair

        :param point_to_find_nearest_coordinate_from: easting/ northing coordinate pair to find the nearest locality from
        :return: dictionary of locality information for the nearest locality
        """

        if self.tree is None:
            self.get_up_to_date_kd_tree()

        print('Locality Microservice: Discovering closest coordinate')

        for element in point_to_find_nearest_coordinate_from:
            if not isinstance(element, int):
                print('Locality Microservice: Invalid input: locality {} is not of type integer'.format(point_to_find_nearest_coordinate_from))
                return {}


        # k is the number of neighbours to return; 'indices' index into the original self.data_points list
        result = self.tree.query(point_to_find_nearest_coordinate_from, k=1)
        nearest_neighbor = self.data_points[result['indices'][0]]

        easting_northing_dict: dict = {'Easting': int(nearest_neighbor[0]), 'Northing': int(nearest_neighbor[1])} # format dictionary for SQL quiery
        locality_info: list = self.handler.return_locality_info_with_coordinates(easting_northing_dict) # get list of dictionary of locality with that coordinate, returns a list of dictionary
        return locality_info[0] if locality_info else {} # extracts the first dictionary

if __name__ == '__main__':
    # Test for normal coordinates
    handler = getLocality()
    normal_query_point = (384844, 397819)
    print('-'*30)
    normal_nearest_locality = (
        handler.find_nearest_locality(normal_query_point))
    print(normal_nearest_locality)

    # Test for erroneous coordinates
    print('\n', '-'*30)
    handler = getLocality()
    erroneous_query_point = ('test', 'invalid')
    erroneous_nearest_locality = (
        handler.find_nearest_locality(erroneous_query_point))
    print(erroneous_nearest_locality)
