from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TypeSpec:
    class_code: str
    builder_code: str
    serializer_code: str


_LISTNODE_CLASS = """\
class ListNode:
    def __init__(self, val: int = 0, next=None) -> None:
        self.val = val
        self.next = next
"""

_LISTNODE_BUILDER = """\
def _build_ListNode(values):
    if not values:
        return None
    head = ListNode(values[0])
    cur = head
    for v in values[1:]:
        cur.next = ListNode(v)
        cur = cur.next
    return head
"""

_LISTNODE_SERIALIZER = """\
def _serialize_ListNode(node):
    result = []
    while node:
        result.append(node.val)
        node = node.next
    return result
"""

_TREENODE_CLASS = """\
class TreeNode:
    def __init__(self, val: int = 0, left=None, right=None) -> None:
        self.val = val
        self.left = left
        self.right = right
"""

_TREENODE_BUILDER = """\
def _build_TreeNode(values):
    if not values:
        return None
    from collections import deque as _deque
    root = TreeNode(values[0])
    queue = _deque([root])
    i = 1
    while queue and i < len(values):
        node = queue.popleft()
        if values[i] is not None:
            node.left = TreeNode(values[i])
            queue.append(node.left)
        i += 1
        if i < len(values) and values[i] is not None:
            node.right = TreeNode(values[i])
            queue.append(node.right)
        i += 1
    return root
"""

_TREENODE_SERIALIZER = """\
def _serialize_TreeNode(root):
    if root is None:
        return []
    from collections import deque as _deque
    result = []
    queue = _deque([root])
    while queue:
        node = queue.popleft()
        if node is None:
            result.append(None)
        else:
            result.append(node.val)
            queue.append(node.left)
            queue.append(node.right)
    while result and result[-1] is None:
        result.pop()
    return result
"""

_GRAPHNODE_CLASS = """\
class GraphNode:
    def __init__(self, val: int = 0, neighbors=None) -> None:
        self.val = val
        self.neighbors = neighbors if neighbors is not None else []
"""

_GRAPHNODE_BUILDER = """\
def _build_GraphNode(adj):
    if not adj:
        return None
    nodes = [GraphNode(val=i + 1) for i in range(len(adj))]
    for i, neighbor_vals in enumerate(adj):
        nodes[i].neighbors = [nodes[v - 1] for v in neighbor_vals]
    return nodes[0]
"""

_GRAPHNODE_SERIALIZER = """\
def _serialize_GraphNode(node):
    if node is None:
        return []
    from collections import deque as _deque
    visited = {}
    queue = _deque([node])
    visited[node.val] = node
    order = []
    while queue:
        n = queue.popleft()
        order.append(n)
        for nb in n.neighbors:
            if nb.val not in visited:
                visited[nb.val] = nb
                queue.append(nb)
    order.sort(key=lambda n: n.val)
    index_map = {n.val: i for i, n in enumerate(order)}
    return [sorted(index_map[nb.val] for nb in n.neighbors) for n in order]
"""

TYPE_REGISTRY: dict[str, TypeSpec] = {
    "ListNode": TypeSpec(
        class_code=_LISTNODE_CLASS,
        builder_code=_LISTNODE_BUILDER,
        serializer_code=_LISTNODE_SERIALIZER,
    ),
    "TreeNode": TypeSpec(
        class_code=_TREENODE_CLASS,
        builder_code=_TREENODE_BUILDER,
        serializer_code=_TREENODE_SERIALIZER,
    ),
    "GraphNode": TypeSpec(
        class_code=_GRAPHNODE_CLASS,
        builder_code=_GRAPHNODE_BUILDER,
        serializer_code=_GRAPHNODE_SERIALIZER,
    ),
}
