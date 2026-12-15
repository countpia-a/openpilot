//! Road decoder equivalent to navigation/vector_tile.py:decode_roads.
//! Any irregular input returns None so Python runs its own path and raises its own error.
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyList};

struct Field<'a> {
    num: u64,
    wire: u8,
    int: u64,
    bytes: &'a [u8],
}

enum Val<'a> {
    Str(&'a str),
    Bool(bool),
    Other,
}

fn varint(d: &[u8], o: &mut usize) -> Option<u64> {
    let mut v: u128 = 0;
    for shift in (0..70).step_by(7) {
        let b = *d.get(*o)?;
        *o += 1;
        v |= ((b & 127) as u128) << shift;
        if b < 128 {
            return u64::try_from(v).ok();
        }
    }
    None
}

fn fields(d: &[u8]) -> Option<Vec<Field<'_>>> {
    let (mut o, mut out) = (0usize, Vec::new());
    while o < d.len() {
        let tag = varint(d, &mut o)?;
        let (num, wire) = (tag >> 3, (tag & 7) as u8);
        if num == 0 {
            return None;
        }
        match wire {
            0 => {
                let int = varint(d, &mut o)?;
                out.push(Field { num, wire, int, bytes: &[] });
            }
            1 | 2 | 5 => {
                let len = match wire {
                    2 => usize::try_from(varint(d, &mut o)?).ok()?,
                    1 => 8,
                    _ => 4,
                };
                let end = o.checked_add(len)?;
                if end > d.len() {
                    return None;
                }
                out.push(Field { num, wire, int: 0, bytes: &d[o..end] });
                o = end;
            }
            _ => return None,
        }
    }
    Some(out)
}

fn integers(d: &[u8]) -> Option<Vec<u64>> {
    let (mut o, mut out) = (0usize, Vec::new());
    while o < d.len() {
        out.push(varint(d, &mut o)?);
    }
    Some(out)
}

fn value(d: &[u8]) -> Option<Val<'_>> {
    for f in fields(d)? {
        if f.num == 1 && f.wire == 2 {
            return Some(Val::Str(std::str::from_utf8(f.bytes).ok()?));
        }
        if f.num == 7 && f.wire == 0 {
            return Some(Val::Bool(f.int != 0));
        }
    }
    Some(Val::Other)
}

fn unzigzag(v: u64) -> i128 {
    let v = v as i128;
    (v >> 1) ^ -(v & 1)
}

fn decode_lines(c: &[u64]) -> Option<Vec<Vec<(i128, i128)>>> {
    let (mut lines, mut line) = (Vec::new(), Vec::new());
    let (mut x, mut y, mut off) = (0i128, 0i128, 0usize);
    while off < c.len() {
        let command = c[off];
        off += 1;
        let (kind, count) = (command & 7, command >> 3);
        if (kind != 1 && kind != 2) || count == 0 || off as u128 + 2 * count as u128 > c.len() as u128 {
            return None;
        }
        if (kind == 1 && count != 1) || (kind == 2 && line.is_empty()) {
            return None;
        }
        for _ in 0..count {
            x += unzigzag(c[off]);
            y += unzigzag(c[off + 1]);
            off += 2;
            if kind == 1 {
                if line.len() >= 2 {
                    lines.push(std::mem::take(&mut line));
                }
                line.clear();
            }
            line.push((x, y));
        }
    }
    if line.len() >= 2 {
        lines.push(line);
    }
    Some(lines)
}

type Props<'a> = Vec<(&'a str, &'a Val<'a>)>;

fn get<'a>(props: &Props<'a>, key: &str) -> Option<&'a Val<'a>> {
    props.iter().rev().find(|(k, _)| *k == key).map(|(_, v)| *v)
}

fn is_str(v: Option<&Val>, s: &str) -> bool {
    matches!(v, Some(Val::Str(x)) if *x == s)
}

fn is_true(v: Option<&Val>) -> bool {
    matches!(v, Some(Val::Bool(true)))
}

fn truthy_oneway(v: Option<&Val>) -> bool {
    is_str(v, "true") || is_true(v)
}

type Road<'py> = (Bound<'py, PyBytes>, String, u64, String, bool, bool, bool);

fn push_lines<'py>(py: Python<'py>, out: &mut Vec<Road<'py>>, geometry: &[u64], kind: &str, extent: u64, detail: &str, flags: (bool, bool, bool)) -> Option<()> {
    for line in decode_lines(geometry)? {
        let mut raw = Vec::with_capacity(line.len() * 16);
        for (x, y) in line {
            raw.extend_from_slice(&(x as f64).to_le_bytes());
            raw.extend_from_slice(&(y as f64).to_le_bytes());
        }
        out.push((PyBytes::new(py, &raw), kind.to_string(), extent, detail.to_string(), flags.0, flags.1, flags.2));
    }
    Some(())
}

fn decode<'py>(py: Python<'py>, data: &[u8]) -> Option<Vec<Road<'py>>> {
    let mut roads = Vec::new();
    for layer in fields(data)? {
        if layer.num != 3 || layer.wire != 2 {
            continue;
        }
        let lf = fields(layer.bytes)?;
        let name = match lf.iter().find(|f| f.num == 1 && f.wire == 2) {
            Some(f) => std::str::from_utf8(f.bytes).ok()?,
            None => "",
        };
        if name != "roads" && name != "road" {
            continue;
        }
        let version = lf.iter().find(|f| f.num == 15 && f.wire == 0).map_or(1, |f| f.int);
        let extent = lf.iter().find(|f| f.num == 5 && f.wire == 0).map_or(4096, |f| f.int);
        if (version != 1 && version != 2) || extent == 0 {
            return None;
        }
        let keys = lf.iter().filter(|f| f.num == 3 && f.wire == 2)
            .map(|f| std::str::from_utf8(f.bytes).ok()).collect::<Option<Vec<_>>>()?;
        let values = lf.iter().filter(|f| f.num == 4 && f.wire == 2)
            .map(|f| value(f.bytes)).collect::<Option<Vec<_>>>()?;
        for feature in lf.iter().filter(|f| f.num == 2 && f.wire == 2) {
            let (mut tags, mut geometry, mut geometry_type) = (Vec::new(), Vec::new(), 0u64);
            for f in fields(feature.bytes)? {
                if f.num == 2 || f.num == 4 {
                    let target = if f.num == 2 { &mut tags } else { &mut geometry };
                    if f.wire == 2 {
                        target.extend(integers(f.bytes)?);
                    } else if f.wire == 0 {
                        target.push(f.int);
                    }
                } else if f.num == 3 && f.wire == 0 {
                    geometry_type = f.int;
                }
            }
            if geometry_type != 2 {
                continue;
            }
            if tags.len() % 2 == 1 {
                return None;
            }
            let mut props: Props = Vec::new();
            for pair in tags.chunks(2) {
                let (k, v) = (usize::try_from(pair[0]).ok()?, usize::try_from(pair[1]).ok()?);
                if k >= keys.len() || v >= values.len() {
                    return None;
                }
                props.push((keys[k], &values[v]));
            }
            if name == "road" {
                let class = match get(&props, "class") {
                    Some(Val::Str(s)) => *s,
                    _ => continue,
                };
                let kind = match class {
                    "motorway" | "trunk" | "primary" | "motorway_link" | "trunk_link" | "primary_link" => "highway",
                    "secondary" | "tertiary" | "secondary_link" | "tertiary_link" => "major_road",
                    "street" | "street_limited" | "service" | "track" => "minor_road",
                    _ => continue,
                };
                let flags = (is_str(get(&props, "structure"), "tunnel"), is_str(get(&props, "structure"), "bridge"),
                             truthy_oneway(get(&props, "oneway")));
                push_lines(py, &mut roads, &geometry, kind, extent, class, flags)?;
                continue;
            }
            let kind = match get(&props, "kind") {
                Some(Val::Str(s)) if matches!(*s, "highway" | "major_road" | "minor_road" | "other") => *s,
                _ => continue,
            };
            let detail = match get(&props, "kind_detail") {
                None => "",
                Some(Val::Str(s)) => *s,
                Some(_) => return None, // Python would keep a non-string detail; let it.
            };
            let flags = (is_true(get(&props, "is_tunnel")), is_true(get(&props, "is_bridge")),
                         is_true(get(&props, "is_oneway")) || truthy_oneway(get(&props, "oneway")));
            push_lines(py, &mut roads, &geometry, kind, extent, detail, flags)?;
        }
    }
    Some(roads)
}

#[pyfunction]
pub fn decode_roads<'py>(py: Python<'py>, data: &[u8]) -> Option<Bound<'py, PyList>> {
    PyList::new(py, decode(py, data)?).ok()
}
