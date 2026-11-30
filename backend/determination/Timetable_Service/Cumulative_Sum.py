from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from typing import List

class VectorPrefixSum:
    """
    Calculates the prefix sum of a given vector using divide and conquer + parallel processing
    Elements in the vector can be any type supporting addition, e.g., float, timedelta, str etc.
    """

    def __init__(self, sequence: list) -> None:
        self.sequence = sequence

    def prefix_sum_recursively(self, input_list: List[int]) -> List[int]:
        """
        Recursively computes the prefix sum of a sequence
        :param input_list: list of elements to be passed in recursively
        :return: list of prefix sums
        """
        try:
            number_of_elements = len(input_list)
            if number_of_elements == 1:
                return input_list  # Base case, call until only 1 item left

            mid = number_of_elements // 2   # split list down the middle into two
            left_part, right_part = input_list[:mid], input_list[mid:]

            with ThreadPoolExecutor() as executor: # Process both halves in parallel
                left_future = executor.submit(self.prefix_sum_recursively, left_part)
                right_future = executor.submit(self.prefix_sum_recursively, right_part)
                left_half = left_future.result()
                right_half = right_future.result()

            # Merge back into one single list
            for i in range(len(right_half)): right_half[i] += left_half[-1]
            return left_half + right_half
        except Exception as e:
            print(f'An error occurred during recursive prefix sum calculation: {e}')
            return []

    def compute_prefix_sum(self) -> List[int]:
        if len(self.sequence) <= 1: return self.sequence
        prefix_sums = self.prefix_sum_recursively(self.sequence)
        return prefix_sums

if __name__ == '__main__':

    normal_odd_sequence = [1, 2, 3, 4, 5]
    normal_even_sequence = [8, 12, 19, 514, 4, 8]
    normal_time_sequence = [timedelta(minutes=3, seconds=20),
                            timedelta(minutes=2, seconds=10)]
    boundary_sequence = [1]
    boundary_empty_sequence = []
    erroneous_sequence = [None, '']


    sequences = [normal_odd_sequence, normal_even_sequence,
                 normal_time_sequence, boundary_sequence,
                 boundary_empty_sequence, erroneous_sequence]
    for sequence in sequences:
        print('-' * 50)
        handler = VectorPrefixSum(sequence=sequence)
        print(handler.compute_prefix_sum())
