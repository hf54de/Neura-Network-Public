// Copyright © 2026 Helwig Fülling
// SPDX-License-Identifier: GPL-3.0-only
// Read-only forward evaluation. The training engine is deliberately independent.
use std::slice;

#[repr(C)]
struct Node { begin: usize, end: usize, bias: f64, activation: u32, input: u32 }
#[repr(C)]
struct Edge { source: usize, weight: f64 }
#[repr(C)]
struct Problem {
    nodes: *const Node, node_count: usize,
    edges: *const Edge, edge_count: usize,
    inputs: *const usize, input_count: usize,
    outputs: *const usize, output_count: usize,
    exp: extern "C" fn(f64) -> f64,
    tanh: extern "C" fn(f64) -> f64,
}

#[unsafe(no_mangle)]
unsafe extern "C" fn forward_batch(problem: *const Problem, records: *const f64,
                                  count: usize, results: *mut f64) -> u32 {
    if problem.is_null() || records.is_null() || results.is_null() { return 1; }
    let p = unsafe { &*problem };
    let Some(input_len) = count.checked_mul(p.input_count) else { return 1; };
    let Some(output_len) = count.checked_mul(p.output_count) else { return 1; };
    let nodes = unsafe { slice::from_raw_parts(p.nodes, p.node_count) };
    let edges = unsafe { slice::from_raw_parts(p.edges, p.edge_count) };
    let inputs = unsafe { slice::from_raw_parts(p.inputs, p.input_count) };
    let outputs = unsafe { slice::from_raw_parts(p.outputs, p.output_count) };
    let records = unsafe { slice::from_raw_parts(records, input_len) };
    let results = unsafe { slice::from_raw_parts_mut(results, output_len) };
    if inputs.iter().chain(outputs).any(|&id| id >= p.node_count) { return 1; }
    for (id, node) in nodes.iter().enumerate() {
        if node.begin > node.end || node.end > edges.len() { return 1; }
        if edges[node.begin..node.end].iter().any(|e| e.source >= id) { return 1; }
    }
    let mut values = vec![0.0; p.node_count];
    for row in 0..count {
        for (column, &id) in inputs.iter().enumerate() {
            let value = records[row * p.input_count + column];
            if !value.is_finite() { return 2; }
            values[id] = value;
        }
        for (id, node) in nodes.iter().enumerate() {
            if node.input != 0 { continue; }
            let mut sum = 0.0;
            for edge in &edges[node.begin..node.end] {
                sum += values[edge.source] * edge.weight;
            }
            let z = sum + node.bias;
            let value = match node.activation {
                1 => z,
                2 => z.max(0.0),
                3 => if z >= 0.0 { 1.0 / (1.0 + (p.exp)(-z)) }
                     else { let e = (p.exp)(z); e / (1.0 + e) },
                4 => (p.tanh)(z),
                _ => f64::NAN,
            };
            if !z.is_finite() || !value.is_finite() { return 2; }
            values[id] = value;
        }
        for (column, &id) in outputs.iter().enumerate() {
            results[row * p.output_count + column] = values[id];
        }
    }
    0
}
