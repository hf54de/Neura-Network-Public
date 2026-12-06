"""Compare saved starting values across compatible history formats."""


def same_initialization(first, second):
    """Ignore absent legacy metadata, while respecting known activations/topology."""
    def parts(run):
        state = run.get("initial_network_state")
        if not isinstance(state, dict):
            return None
        try:
            neurons = {node["id"]: node for node in state["neurons"]}
            edges = {edge["id"]: edge for edge in state["connections"]}
            if (not neurons or len(neurons) != len(state["neurons"])
                    or len(edges) != len(state["connections"])):
                return None
            biases = {key: node["bias"] for key, node in neurons.items()}
            weights = {key: edge["weight"] for key, edge in edges.items()}
            activations = {}
            for item in (run.get("training_context") or {}).get("activations", []):
                activations[item[0]] = item[2]
            for node in (run.get("network_state") or {}).get("neurons", []):
                if "activation" in node:
                    activations[node["id"]] = node["activation"]
            for node in neurons.values():
                if "activation" in node:
                    activations[node["id"]] = node["activation"]
            return biases, weights, edges, activations
        except (KeyError, TypeError, IndexError, AttributeError):
            return None

    a, b = parts(first), parts(second)
    if a is None or b is None or a[:2] != b[:2]:
        return False
    for edge_id in a[2]:
        for endpoint in ("source", "target"):
            if (endpoint in a[2][edge_id] and endpoint in b[2][edge_id]
                    and a[2][edge_id][endpoint] != b[2][edge_id][endpoint]):
                return False
    return all(a[3][node_id] == b[3][node_id] for node_id in a[3].keys() & b[3].keys())
