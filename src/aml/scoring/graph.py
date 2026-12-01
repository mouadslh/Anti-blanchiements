"""Deterministic directed transaction graph summaries for offline analysis."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any


def graph_snapshot_features(
    transactions: Iterable[dict[str, Any]], *, as_of: datetime, window_days: int = 7
) -> dict[str, dict[str, float]]:
    """Return account graph features using only transfers in ``(as_of-window, as_of]``.

    Edges are directed from source to target. External counterparties are excluded from graph
    topology; amounts are summed per directed pair. Strongly connected components identify
    accounts participating in directed cycles. Communities use undirected modularity solely as
    a descriptive grouping and are not interpreted as proof of illicit activity.
    """
    try:
        import networkx as nx
    except ImportError as exc:
        raise RuntimeError("Install the optional graph dependency with `pip install -e '.[models]'`.") from exc

    if window_days < 1:
        raise ValueError("window_days must be positive")
    start = as_of - timedelta(days=window_days)
    graph = nx.DiGraph()
    for row in transactions:
        timestamp = datetime.fromisoformat(str(row["timestamp"]))
        source, target = str(row["source_account_id"]), str(row["target_account_id"])
        if timestamp <= start or timestamp > as_of or not target.startswith("acct-"):
            continue
        amount = float(row["amount"])
        if amount <= 0:
            continue
        if graph.has_edge(source, target):
            graph[source][target]["weight"] += amount
            graph[source][target]["transactions"] += 1
        else:
            graph.add_edge(source, target, weight=amount, transactions=1)

    if graph.number_of_nodes() == 0:
        return {}
    pagerank = nx.pagerank(graph, weight="weight")
    cycle_nodes = {
        node
        for component in nx.strongly_connected_components(graph)
        if len(component) > 1
        for node in component
    }
    undirected = graph.to_undirected()
    communities = (
        nx.community.greedy_modularity_communities(undirected, weight="weight")
        if undirected.number_of_edges()
        else [{node} for node in undirected]
    )
    community_size = {node: len(group) for group in communities for node in group}

    result: dict[str, dict[str, float]] = {}
    for node in graph:
        incoming = list(graph.in_edges(node, data=True))
        outgoing = list(graph.out_edges(node, data=True))
        result[node] = {
            "graph_in_degree_7d": float(len(incoming)),
            "graph_out_degree_7d": float(len(outgoing)),
            "graph_in_amount_7d_mad": float(sum(edge[2]["weight"] for edge in incoming)),
            "graph_out_amount_7d_mad": float(sum(edge[2]["weight"] for edge in outgoing)),
            "graph_cycle_member_7d": float(node in cycle_nodes),
            "graph_pagerank_7d": float(pagerank[node]),
            "graph_community_size_7d": float(community_size.get(node, 1)),
        }
    return result
