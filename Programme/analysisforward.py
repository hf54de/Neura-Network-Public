"""Detached, read-only network evaluation for analysis, with an optional Rust backend."""
import ctypes as c
from functools import lru_cache
import math
import os
from pathlib import Path

from activationfunctions import ActivationFunctions
from neurontype import NeuronType
from trainingdataio import TrainingDataIO


def iter_dataset_outputs(network, records, inputs, outputs, text, *, batch_size=128):
    """Yield (record index, record, internal outputs) from one detached snapshot."""
    if not records:
        return
    evaluator = AnalysisForward(network, [m["neuron"].id for m in inputs],
                                [m["neuron"].id for m in outputs])
    size = max(1, min(int(batch_size), 128 if evaluator.native else 8))
    for start in range(0, len(records), size):
        batch = records[start:start + size]
        scaled = [[TrainingDataIO.scale_value(record[m["column_index"]], m["calibration"],
                                              translator=text) for m in inputs] for record in batch]
        results = evaluator.evaluate(scaled)
        for offset, (record, values) in enumerate(zip(batch, results)):
            yield start + offset, record, values


def evaluate_batches(evaluator, rows, *, canceled=None):
    """Evaluate a scaled curve grid with bounded batches and optional cancellation."""
    result = []
    size = 128 if evaluator.native else 8
    for start in range(0, len(rows), size):
        if canceled is not None and canceled():
            return None
        result.extend(evaluator.evaluate(rows[start:start + size]))
    if canceled is not None and canceled():
        return None
    return result


def characteristic_points(network, inputs, output, selected_input_id, raw_xs,
                          fixed_values, text, *, evaluator=None):
    """Compute raw characteristic points without changing the network runtime."""
    raw_xs = list(raw_xs)
    if evaluator is None:
        evaluator = AnalysisForward(network, [m["neuron"].id for m in inputs], [output["neuron"].id])
    rows = [[TrainingDataIO.scale_value(
        x if m["neuron"].id == selected_input_id else fixed_values[m["neuron"].id],
        m["calibration"], translator=text) for m in inputs] for x in raw_xs]
    values = evaluate_batches(evaluator, rows)
    return [(x, TrainingDataIO.unscale_value(row[0], output["calibration"], translator=text))
            for x, row in zip(raw_xs, values)]


class Node(c.Structure):
    _fields_ = [("begin", c.c_size_t), ("end", c.c_size_t), ("bias", c.c_double),
                ("activation", c.c_uint32), ("input", c.c_uint32)]


class Edge(c.Structure):
    _fields_ = [("source", c.c_size_t), ("weight", c.c_double)]


class Problem(c.Structure):
    _fields_ = [("nodes", c.POINTER(Node)), ("node_count", c.c_size_t),
                ("edges", c.POINTER(Edge)), ("edge_count", c.c_size_t),
                ("inputs", c.POINTER(c.c_size_t)), ("input_count", c.c_size_t),
                ("outputs", c.POINTER(c.c_size_t)), ("output_count", c.c_size_t),
                ("exp", c.c_void_p), ("tanh", c.c_void_p)]


@lru_cache(maxsize=1)
def load_analysis_library():
    try:
        library = c.CDLL(str(Path(__file__).resolve().parent / "rust" / "analysis.dll"))
        runtime = c.CDLL("ucrtbase.dll")
        forward = library.forward_batch
        forward.argtypes = [c.POINTER(Problem), c.POINTER(c.c_double), c.c_size_t,
                            c.POINTER(c.c_double)]
        forward.restype = c.c_uint32
        return library, runtime, forward
    except (OSError, AttributeError):
        return None


class AnalysisForward:
    def __init__(self, network, input_ids, output_ids, *, native=True):
        validation = network.validate_network()
        if not validation["valid"]:
            raise ValueError("\n".join(validation["errors"]))
        order = network.get_topological_order()
        index = {node.id: i for i, node in enumerate(order)}
        if set(input_ids) != {n.id for n in order if n.neuron_type == NeuronType.INPUT}:
            raise ValueError("Analysis input assignments do not match the network.")
        self.inputs = [index[i] for i in input_ids]
        self.outputs = [index[i] for i in output_ids]
        self.nodes = []
        edges, nodes = [], []
        codes = {"Linear": 1, "ReLU": 2, "Sigmoid": 3, "Tanh": 4}
        for node in order:
            incoming = [(index[e.source_neuron.id], float(e.weight))
                        for e in node.incoming_connections]
            is_input = node.neuron_type == NeuronType.INPUT
            self.nodes.append((is_input, float(node.bias), node.activation_function, incoming))
            begin = len(edges)
            edges.extend(Edge(source, weight) for source, weight in incoming)
            nodes.append(Node(begin, len(edges), node.bias, codes[node.activation_function], int(is_input)))
        backend = (load_analysis_library() if native and
                   os.environ.get("NEURONNET_TRAINING_BACKEND") != "python" else None)
        self.native = backend is not None
        if backend is not None:
            self.library, self.runtime, self.forward = backend
            self.problem = Problem(
                (Node * len(nodes))(*nodes), len(nodes), (Edge * len(edges))(*edges), len(edges),
                (c.c_size_t * len(self.inputs))(*self.inputs), len(self.inputs),
                (c.c_size_t * len(self.outputs))(*self.outputs), len(self.outputs),
                c.cast(self.runtime.exp, c.c_void_p), c.cast(self.runtime.tanh, c.c_void_p))

    def evaluate(self, rows):
        if not rows:
            return []
        if any(len(row) != len(self.inputs) for row in rows):
            raise ValueError("Invalid analysis input width.")
        if self.native:
            data = (c.c_double * (len(rows) * len(self.inputs)))(*(v for row in rows for v in row))
            result = (c.c_double * (len(rows) * len(self.outputs)))()
            status = self.forward(c.byref(self.problem), data, len(rows), result)
            if status:
                raise ValueError(f"Rust analysis error {status}.")
            width = len(self.outputs)
            return [list(result[i*width:(i+1)*width]) for i in range(len(rows))]
        result = []
        for row in rows:
            if not all(math.isfinite(v) for v in row):
                raise ValueError("Nonfinite analysis input.")
            values = [0.0] * len(self.nodes)
            for index, value in zip(self.inputs, row):
                values[index] = value
            for index, (is_input, bias, activation, incoming) in enumerate(self.nodes):
                if is_input:
                    continue
                total = 0.0
                for source, weight in incoming:
                    total += values[source] * weight
                z = total + bias
                value = ActivationFunctions.apply(activation, z)
                if not math.isfinite(z) or not math.isfinite(value):
                    raise ValueError("Nonfinite analysis result.")
                values[index] = value
            result.append([values[index] for index in self.outputs])
        return result
