import math
from dataclasses import dataclass
from typing import List, Tuple, Optional, Dict, Any, Sequence


@dataclass
class KDTreeNode:
    point: Tuple[float, ...]
    index: int  # position of this point in the list the tree was built from
    axis: int
    left: Optional['KDTreeNode'] = None
    right: Optional['KDTreeNode'] = None


class PriorityQueue:
    """
    Bounded priority queue holding the k points closest to target_point found so far.
    Distances are stored squared to avoid repeated square roots during the search.
    """

    def __init__(self, k: int, target_point: Tuple[float, ...]):
        if k <= 0:
            raise ValueError("k must be positive")

        self.max_size = k
        self.target_point = target_point
        self.queue: List[Tuple[float, int, Tuple[float, ...]]] = []  # (squared distance, index, point)

    def calculate_distance(self, point: Tuple[float, ...]) -> float:
        """Calculate squared Euclidean distance between point and the target point."""
        if len(point) != len(self.target_point):
            raise ValueError("Points must have same dimensions")

        return sum((a - b) ** 2 for a, b in zip(point, self.target_point))

    def enqueue(self, point: Tuple[float, ...], index: int) -> None:
        """Add point to queue, maintaining only the k nearest points."""
        try:
            distance = self.calculate_distance(point)

            # If queue not full, add point
            if len(self.queue) < self.max_size:
                self.queue.append((distance, index, point))
                self.queue.sort()
                return

            # If distance is less than largest distance in queue, replace the furthest point
            if distance < self.queue[-1][0]:
                self.queue.pop()
                self.queue.append((distance, index, point))
                self.queue.sort()

        except (TypeError, ValueError) as e:
            raise ValueError(f"Invalid point: {point}") from e

    def get_max_distance(self) -> float:
        """Get the largest squared distance in the queue (infinity until the queue is full)."""
        if len(self.queue) < self.max_size:
            return float('inf')
        return self.queue[-1][0]

    def get_nearest_neighbors(self) -> Dict[str, List[Any]]:
        """Return Euclidean distances, points and original indices of the k nearest neighbours, nearest first."""
        return {
            "distances": [math.sqrt(entry[0]) for entry in self.queue],
            "indices": [entry[1] for entry in self.queue],
            "points": [entry[2] for entry in self.queue]
        }


class KDTree:
    """K-dimensional tree for efficient nearest neighbour search."""

    def __init__(self, points: Sequence[Sequence[float]]):
        points = [tuple(float(value) for value in p) for p in points]  # accepts lists, tuples or numpy rows

        if not points:
            raise ValueError("Cannot build KD-Tree with empty point set")
        if not all(len(p) == len(points[0]) for p in points):
            raise ValueError("All points must have the same dimension")

        self.dimensions = len(points[0])
        self.root = self._build_tree(list(enumerate(points)))

    def _build_tree(self, indexed_points: List[Tuple[int, Tuple[float, ...]]], depth: int = 0) -> Optional[KDTreeNode]:
        """Recursively build a balanced KD-Tree by splitting on the median of alternating axes."""
        if not indexed_points:
            return None

        axis = depth % self.dimensions

        # Sort points by current axis and find median
        indexed_points.sort(key=lambda item: item[1][axis])
        median_idx = len(indexed_points) // 2
        index, point = indexed_points[median_idx]

        return KDTreeNode(
            point=point,
            index=index,
            axis=axis,
            left=self._build_tree(indexed_points[:median_idx], depth + 1),
            right=self._build_tree(indexed_points[median_idx + 1:], depth + 1)
        )

    def query(self, target: Sequence[float], k: int = 1) -> Dict[str, List[Any]]:
        """
        Find the k nearest neighbours to target with a recursive depth-first search.

        :return: {'distances': [...], 'indices': [...], 'points': [...]}, ordered nearest first.
                 'indices' refer to positions in the list the tree was built from.
        """
        if k <= 0:
            raise ValueError("k must be positive")
        if len(target) != self.dimensions:
            raise ValueError(f"Target point must have {self.dimensions} dimensions")

        target = tuple(target)
        pq = PriorityQueue(k, target)

        def search(node: Optional[KDTreeNode]) -> None:
            if not node:
                return

            pq.enqueue(node.point, node.index)

            axis = node.axis
            diff = target[axis] - node.point[axis]

            # Recursively search the side of the splitting plane the target lies on first
            next_node = node.left if diff < 0 else node.right
            other_node = node.right if diff < 0 else node.left

            search(next_node)

            # Only search the other side if the splitting plane is closer than the current k-th neighbour
            if diff * diff < pq.get_max_distance():
                search(other_node)

        search(self.root)
        return pq.get_nearest_neighbors()


if __name__ == '__main__':
    tree = KDTree([(2, 3), (5, 4), (9, 6), (4, 7), (8, 1), (7, 2)])
    print(tree.query((9, 2), k=2))  # expect (8, 1) then (7, 2)
