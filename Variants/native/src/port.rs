//! Digest and spawn checks for validated, canonical scene updates.
//! Never serialize floats again. Splice the exact canonical Python JSON for each changed item.
#![forbid(unsafe_code)]

use serde::Deserialize;
use serde_json::value::RawValue;
use sha2::{Digest, Sha256};

#[derive(Deserialize)]
struct Packet<'a> {
    schema: u32,
    #[serde(borrow)]
    base: &'a RawValue,
    #[serde(borrow)]
    rows: Vec<Vec<(usize, &'a RawValue)>>,
}
#[derive(Deserialize)]
struct Base<'a> {
    dimension: &'a str,
    #[serde(borrow)]
    items: Vec<&'a RawValue>,
}
#[derive(Deserialize)]
struct Object<'a> {
    kind: &'a str,
    solid: bool,
    position: [f64; 3],
    size: [f64; 3],
    yaw: f64,
}
#[derive(Clone, Copy)]
struct BoxCheck {
    position: [f64; 3],
    extent: [f64; 3],
    solid: bool,
    spawn: bool,
    c: f64,
    s: f64,
}
impl BoxCheck {
    fn parse(raw: &RawValue) -> Option<Self> {
        let item: Object = serde_json::from_str(raw.get()).ok()?;
        let [w, h, d] = item.size;
        let angle = item.yaw.to_radians();
        Some(Self {
            position: item.position,
            extent: [w / 2. + 0.21, h / 2., d / 2. + 0.21],
            solid: item.solid,
            spawn: item.kind == "spawn",
            c: angle.cos(),
            s: angle.sin(),
        })
    }
    fn hit(&self, pos: [f64; 3], two: bool) -> bool {
        if !self.solid {
            return false;
        }
        let [mut x, mut y, mut z] = [
            pos[0] - self.position[0],
            pos[1] - self.position[1],
            pos[2] - self.position[2],
        ];
        let (c, s) = (self.c, self.s);
        if two {
            (x, y) = (x * c - y * s, x * s + y * c);
        } else {
            (x, z) = (x * c - z * s, x * s + z * c);
        }
        let [w, h, d] = self.extent;
        x.abs() < w && (two || z.abs() < d) && y > -h - 1.2 && y < h - 0.015
    }
}
fn score(packet: &str) -> Option<String> {
    let p: Packet = serde_json::from_str(packet).ok()?;
    if p.schema != 1 || p.rows.len() > 256 {
        return None;
    }
    let raw = p.base.get();
    let d: Base = serde_json::from_str(raw).ok()?;
    if d.items.is_empty() || d.items.len() > 500 {
        return None;
    }
    let two = match d.dimension {
        "2d" => true,
        "3d" => false,
        _ => return None,
    };
    let mut boxes = Vec::with_capacity(d.items.len());
    let mut offsets = Vec::with_capacity(d.items.len());
    let mut cursor = raw.find("\"items\":[")? + 9;
    for entry in &d.items {
        let s = entry.get();
        if !raw.get(cursor..)?.starts_with(s) {
            return None;
        }
        offsets.push((cursor, cursor + s.len()));
        boxes.push(BoxCheck::parse(entry)?);
        cursor += s.len() + 1;
    }
    let origin = boxes.iter().position(|a| a.spawn)?;
    let mut rows = Vec::with_capacity(p.rows.len());
    for mut changes in p.rows {
        if changes.len() > 256 {
            return None;
        }
        changes.sort_unstable_by_key(|change| change.0);
        let mut wall = boxes.clone();
        let mut hash = Sha256::new();
        let mut prev = 0;
        for (idx, new) in changes {
            let (lo, hi) = *offsets.get(idx)?;
            hash.update(raw.as_bytes().get(prev..lo)?);
            hash.update(new.get().as_bytes());
            prev = hi;
            *wall.get_mut(idx)? = BoxCheck::parse(new)?;
        }
        hash.update(raw.as_bytes().get(prev..)?);
        let center = wall[origin].position;
        let hits: Vec<usize> = wall
            .iter()
            .enumerate()
            .filter_map(|(idx, item)| item.hit(center, two).then_some(idx))
            .collect();
        rows.push((hex::encode(hash.finalize()), hits));
    }
    serde_json::to_string(&rows).ok()
}

pub fn assess(packet: String) -> Result<String, String> {
    Ok(score(&packet).unwrap_or_else(|| "invalid".to_owned()))
}

#[cfg(test)]
mod tests {
    use super::*;
    const ORIGIN: &str =
        r#"{"kind":"spawn","position":[0,0,0],"size":[1,1,1],"solid":false,"yaw":0}"#;
    const WALL: &str =
        r#"{"kind":"box","position":[0.0,0,0],"size":[1.0,1,1],"solid":true,"yaw":-37.1}"#;
    #[test]
    fn stable() {
        let raw = format!(r#"{{"dimension":"3d","items":[{ORIGIN},{WALL}],"title":"Gateway"}}"#);
        let packet = format!(r#"{{"base":{raw},"rows":[[],[[1,{WALL}]]],"schema":1}}"#);
        let hash = hex::encode(Sha256::digest(raw.as_bytes()));
        let expected = format!(r#"[["{hash}",[1]],["{hash}",[1]]]"#);
        assert_eq!(score(&packet), Some(expected));
    }
    #[test]
    fn bounded() {
        assert!(score("{}").is_none());
        let packet = format!(
            r#"{{"base":{{"dimension":"2d","items":[{ORIGIN}]}},"rows":[[[1,{WALL}]]],"schema":1}}"#
        );
        assert!(score(&packet).is_none());
    }
}
