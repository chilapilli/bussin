import xml.etree.ElementTree as ET
from parser import parser_interface

class XMLParserUtils():
    @staticmethod
    def strip_namespaces(tree):
        """
        Strips namespaces from an ElementTree object.
        """
        for elem in tree.iter():
            elem.tag = elem.tag.split('}')[-1] if '}' in elem.tag else elem.tag
        return tree

    @staticmethod
    def get_text_or_default(element: ET.Element, *tags, default=''):

        # get the values of any number of tags in an xml element, or return a default value (default = '')
        nested_element = XMLParserUtils.get_nested_element(element, *tags)
        return nested_element.text if nested_element is not None else default

    @staticmethod
    def get_nested_element(element, *tags):
        for tag in tags:
            element = element.find(tag)
            if element is None:
                return None
        return element


# Module-level aliases so callers can import the helpers directly
strip_namespaces = XMLParserUtils.strip_namespaces
get_text_or_default = XMLParserUtils.get_text_or_default
get_nested_element = XMLParserUtils.get_nested_element


class XMLParser(parser_interface.ParserInterface):

    def __init__(self, file_name: str):

        self.type = 'xml handler'
        self.root = None

        try:
            tree = ET.parse(file_name)
            root = tree.getroot()
            xml_string = ET.tostring(root, encoding='unicode', method='xml')
            # self.root = strip_namespaces(ET.fromstring(xml_string))
            self.root = XMLParserUtils.strip_namespaces(ET.fromstring(xml_string))

        except FileNotFoundError:
            print(f"Error: File not found: {file_name}")

        except ET.ParseError as e:
            print(f"Error parsing XML: {e}")

    def extract_by_tag(self, tag: str, element=None) -> list:

        """

        Recursively searches through all child of element to extract elements in a tag

        :param tag: the name of the tag whose content are to be extracted
        :param element: the scope from which the tag is searched, starts at root by default
        :return: a list of elements with a particular tag
        """

        if element is None:
            element = self.root

        results = []

        if element.tag == tag:
            results.append(element)

        for child in element:
            results.extend(self.extract_by_tag(element=child, tag=tag))

        return results

    def extract_by_tag_value(self, parent_tag: str, tag: str, value: str) -> list:

        values_under_parent_tag = XMLParser.render_elements(self.extract_by_tag(tag=parent_tag))
        outList = []

        for dictionary in values_under_parent_tag:

            if str(dictionary[tag]) == value:
                outList.append(dictionary)

        return outList

    @staticmethod
    def render_elements(element_list) -> list:
        outList = []
        for element in element_list:

            temp = {}
            for attribute in element:
                tag = attribute.tag
                text = attribute.text

                if not list(attribute) and not text:  # self closing elements, e.g. <element />
                    temp[tag] = True
                else:

                    try:
                        if "\n" in text:
                            temp[tag] = XMLParser.render_elements([attribute])
                        else:
                            temp[tag] = text
                    except TypeError:
                        pass
            outList.append(temp)
        return outList
