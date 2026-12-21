//! Read-only numeric checks. The parent process validates the GLB and supplies typed spans.
#![forbid(unsafe_code)]

use serde::{Deserialize, Serialize};
use std::fs::File;
use std::io::{Read, Seek, SeekFrom};

#[derive(Deserialize)]
struct Plan {
    schema: u8,
    jobs: Vec<Job>,
}
#[derive(Deserialize)]
struct Job {
    path: String,
    size: u64,
    blocks: Vec<Block>,
}
type Layout = [usize; 3];
#[derive(Deserialize)]
struct Block {
    count: usize,
    limit: usize,
    position: Layout,
    indices: Option<[usize; 4]>,
    sets: Vec<[Layout; 2]>,
}
#[derive(Serialize)]
struct Report {
    schema: u8,
    rows: Vec<Stats>,
}

#[derive(Serialize, Default)]
struct Stats {
    bad_positions: usize,
    bad_indices: usize,
    bad_joints: usize,
    bad_weights: usize,
    no_influence: usize,
    sum_mismatch: usize,
    over_four: usize,
    max_influences: usize,
    missing_skin: usize,
    missing_weights: usize,
}

struct Column {
    bytes: Vec<u8>,
    stride: usize,
    kind: usize,
}

impl Column {
    fn read(f: &mut File, size: u64, layout: Layout, n: usize, width: usize) -> Option<Self> {
        let [offset, stride, kind] = layout;
        let elem = width
            * match kind {
                5121 => 1,
                5123 => 2,
                5125 | 5126 => 4,
                _ => return None,
            };
        if !(elem..=252).contains(&stride) || !(1..=54_000_000).contains(&n) {
            return None;
        }
        let len = (n - 1).checked_mul(stride)?.checked_add(elem)?;
        if offset.checked_add(len)? > size as usize {
            return None;
        }
        f.seek(SeekFrom::Start(offset as u64)).ok()?;
        let mut bytes = Vec::new();
        bytes.try_reserve_exact(len).ok()?;
        f.take(len as u64).read_to_end(&mut bytes).ok()?;
        (len == bytes.len()).then_some(Self {
            bytes,
            stride,
            kind,
        })
    }

    // The width, stride and complete last element are checked once in read().
    #[inline]
    fn value(&self, i: usize, j: usize) -> Option<f64> {
        let row = self.bytes.get(i * self.stride..)?;
        Some(match self.kind {
            5121 => *row.get(j)? as f64,
            5123 => u16::from_le_bytes(row.get(j * 2..j * 2 + 2)?.try_into().ok()?) as f64,
            5125 => u32::from_le_bytes(row.get(j * 4..j * 4 + 4)?.try_into().ok()?) as f64,
            5126 => f32::from_le_bytes(row.get(j * 4..j * 4 + 4)?.try_into().ok()?) as f64,
            _ => return None,
        })
    }
}

fn inspect(job: Job) -> Option<Stats> {
    if !(32..=536_870_912).contains(&job.size) || job.blocks.len() > 4096 {
        return None;
    }
    let mut f = File::open(job.path).ok()?;
    if f.metadata().ok()?.len() != job.size {
        return None;
    }
    let mut stats = Stats::default();
    let mut budget = 6_000_000usize;
    for block in job.blocks {
        let n = block.count;
        budget = budget.checked_sub(n)?;
        let limit = block.limit;
        let p = Column::read(&mut f, job.size, block.position, n, 3)?;
        for i in 0..n {
            let ok = p.value(i, 0)?.is_finite()
                && p.value(i, 1)?.is_finite()
                && p.value(i, 2)?.is_finite();
            stats.bad_positions += usize::from(!ok);
        }
        if let Some([o, s, t, count]) = block.indices {
            let ix = Column::read(&mut f, job.size, [o, s, t], count, 1)?;
            for i in 0..count {
                stats.bad_indices += usize::from(ix.value(i, 0)? >= n as f64);
            }
        }
        if block.sets.is_empty() {
            if limit > 0 {
                stats.missing_weights += n;
            }
            continue;
        }
        if limit == 0 {
            stats.missing_skin += n;
        }
        if block.sets.len() > 4 {
            return None;
        }
        let mut sets = Vec::new();
        for [j, w] in block.sets {
            let den = match w[2] {
                5121 => 255.,
                5123 => 65535.,
                5126 => 1.,
                _ => return None,
            };
            sets.push((
                Column::read(&mut f, job.size, j, n, 4)?,
                Column::read(&mut f, job.size, w, n, 4)?,
                den,
            ));
        }
        for i in 0..n {
            let (mut total, mut active, mut bad, mut invalid) = (0.0, 0, false, false);
            for (j, w, div) in &sets {
                for k in 0..4 {
                    invalid |= limit != 0 && j.value(i, k)? >= limit as f64;
                    let val = w.value(i, k)? / div;
                    active += usize::from(val > 0.);
                    bad |= !(0.0..=1.0).contains(&val);
                    total += val;
                }
            }
            stats.bad_joints += usize::from(invalid);
            stats.bad_weights += usize::from(bad);
            stats.no_influence += usize::from(active == 0);
            stats.sum_mismatch += usize::from(!total.is_finite() || (total - 1.).abs() > 0.01);
            stats.over_four += usize::from(active > 4);
            stats.max_influences = stats.max_influences.max(active);
        }
    }
    Some(stats)
}

fn run(text: &str) -> Option<String> {
    let Plan { schema, jobs } = serde_json::from_str(text).ok()?;
    if schema != 1 || !(1..=64).contains(&jobs.len()) {
        return None;
    }
    let rows = jobs.into_iter().map(inspect).collect::<Option<Vec<_>>>()?;
    serde_json::to_string(&Report { schema, rows }).ok()
}

pub fn scan(plan: String) -> Result<String, String> {
    Ok(run(&plan).unwrap_or_else(|| "invalid".to_owned()))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn invalid_plans_are_data_errors() {
        for plan in [
            "",
            "{}",
            r#"{"schema":2,"jobs":[]}"#,
            r#"{"schema":1,"jobs":[]}"#,
        ] {
            assert_eq!(scan(plan.to_string()), Ok("invalid".into()));
        }
    }
    #[test]
    fn interleaved_and_short_reads() {
        let c = Column {
            bytes: vec![1, 0, 9, 3, 0, 1],
            stride: 4,
            kind: 5123,
        };
        assert_eq!(c.value(0, 0), Some(1.));
        assert_eq!(c.value(1, 0), Some(256.));
        assert_eq!(c.value(1, 1), None);
    }
}
