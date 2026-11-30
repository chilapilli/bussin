from abc import ABC, abstractmethod

class ParserInterface(ABC):
    """
    An interface that all specific parsers should implement.
    """
    @abstractmethod
    def extract_by_tag(self, tag: str, element) -> list:
        """
        Extract and return all contents under the specified tag as a list.

        :param tag: The tag to extract data from
        :return: List of contents under the specified tag
        """
        pass

    @abstractmethod
    def extract_by_tag_value(self, parent_tag: str, tag: str, value: str) -> list:

        """

        Extracts the entire record whose value under the tag 'tag' matches value

        :param parent_tag: the immediate parent of <tag>, allow the scope to be specified
        :param tag: name of the tag whose value has to be 'value'
        :param value: coordinate_to_search_from value within the tag
        :return: a list containing all the attributes, empty list if not found
        """
        pass
