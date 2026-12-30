"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { runInNewContext } = require("node:vm");
const { status, economics, plan, expectedBuyers } = require("../preview/metrics.js");

const root = join(__dirname, "..");
const read = path => readFileSync(join(root, path), "utf8");
const results = JSON.parse(read("reports/effects_results.json"));
const { primary } = results;
const settings = JSON.parse(read("config/plan.json"));

// The three audit grids contain only simple labels and numeric fields.
function grid(name) {
  const csv = read("history/audit/reports/scenario_" + name + ".csv");
  assert.ok(!csv.includes('"'));
  const [header, ...rows] = csv.trim().split(/\r?\n/);
  const keys = header.split(",");
  return rows.map(line => {
    const fields = line.split(",");
    assert.equal(fields.length, keys.length);
    return Object.fromEntries(keys.map((key, index) => [
      key, ["population", "treatment"].includes(key) ? fields[index] : Number(fields[index]),
    ]));
  });
}

const data = { power: grid("power"), mde: grid("mde"), required: grid("required_n") };
const approx = (value, expected) => assert.ok(Math.abs(value - expected) < 1e-9,
  String(value) + " differs from " + expected);

test("the shipped snapshot drives both campaign cards and all planning options", () => {
  const browser = {};
  runInNewContext(read("preview/data/aggregates.js"), browser);
  runInNewContext(read("preview/metrics.js"), browser);
  const snapshot = browser.HILLSTROM;
  const api = browser.HillMetrics;
  const before = JSON.stringify(snapshot);
  assert.equal(snapshot.n_retained, 64000);
  assert.equal(snapshot.benchmark, results.benchmark);
  for (const group of ["primary", "exploratory_regions", "exploratory_spend", "exploratory_visit"]) {
    assert.equal(snapshot[group].length, results[group].length);
    for (const [i, row] of snapshot[group].entries()) {
      for (const field of ["treatment", "control", "difference", "ci_low", "ci_high", "confidence_level"]) {
        assert.equal(row[field], results[group][i][field]);
      }
    }
  }
  const amounts = [["8207.51", "5156.50", "11383.03"], ["2666.59", "-85.08", "5488.52"]];
  for (const [i, row] of snapshot.primary.entries()) {
    const s = api.economics(row, 100000, 0.02, 15);
    assert.deepEqual([s.net, s.low, s.high].map(x => x.toFixed(2)), amounts[i]);
  }
  for (const base of settings.baseline_rates) {
    for (const delta of settings.effects) {
      for (const power of settings.powers) {
        const shown = api.plan(snapshot, base, delta, power);
        assert.deepEqual(JSON.parse(JSON.stringify(shown)), plan(data, base, delta, power));
      }
    }
  }
  assert.equal(JSON.stringify(snapshot), before);
});

test("a small audience still displays a nonzero expected count without rounding the model", () => {
  const tiny = primary.map(row => economics(row, 1, 0.02, 15));
  assert.deepEqual(tiny.map(s => expectedBuyers(s.purchasers)), ["0.00681", "0.00311"]);
  assert.ok(tiny.every(s => s.net > 0));
  assert.equal(expectedBuyers(0), "0.00");
  assert.equal(expectedBuyers(-0.00001), "-0.00001");
  assert.equal(expectedBuyers(1068.106), "1,068.11");
  assert.throws(() => expectedBuyers(NaN), RangeError);
});

test("browser script exposes exactly the same public API without a module loader", () => {
  const browser = {};
  runInNewContext(read("preview/metrics.js"), browser);
  const api = browser.HillMetrics;
  assert.deepEqual(Object.keys(api).sort(), ["economics", "expectedBuyers", "plan", "status"]);
  assert.ok(Object.isFrozen(api));
  assert.equal(api.status(1, 3, 1), "cross");
  assert.equal(api.economics(primary[1], 100000, 0.02, 15).verdict, "cross");
  assert.equal(api.plan(data, 0.01, 0.001, 0.8).total, 592527);
});

test("10, 20 and 60 per 10,000 change only the comparison with the fixed intervals", () => {
  const original = JSON.stringify(results);
  assert.equal(results.benchmark * 10000, 10);
  for (const [threshold, expected] of [
    [10, ["above", "above"]], [20, ["above", "cross"]], [60, ["cross", "below"]],
  ]) {
    for (const scale of [1, 100, 10000]) {
      assert.deepEqual(primary.map(r =>
        status(r.ci_low * scale, r.ci_high * scale, threshold / 10000 * scale)), expected);
    }
  }
  assert.equal(JSON.stringify(results), original);
});

test("thresholds at endpoints stay unresolved, including a point interval", () => {
  assert.equal(status(-1, 2, -1), "cross");
  assert.equal(status(-1, 2, 2), "cross");
  assert.equal(status(0, 0, 0), "cross");
  assert.equal(status(1e-10, 1, 0), "above");
  assert.equal(status(-1, -1e-10, 0), "below");
  for (const args of [[3, 1, 2], [null, 1, 1], [-Infinity, 1, 0], [0, NaN, 1], [1, 3, "2"]]) {
    assert.throws(() => status(...args), RangeError);
  }
});

test("hypothetical net contribution uses unrounded observed rates and endpoint values", () => {
  const original = JSON.stringify(primary);
  const [men, women] = primary.map(row => economics(row, 100000, 0.02, 15));
  for (const [i, projected] of [men, women].entries()) {
    const difference = [267 / 21307, 189 / 21387][i] - 122 / 21306;
    approx(projected.purchasers, 100000 * difference);
    approx(projected.gross, 1500000 * difference);
    assert.equal(projected.expense, 2000);
    approx(projected.net, projected.gross - projected.expense);
    approx(projected.breakeven, 40 / 3);
  }
  approx(men.net, 8207.50977942354);
  approx(men.low, 5156.499116375794);
  approx(men.high, 11383.031286296247);
  assert.equal(men.verdict, "above");
  approx(women.net, 2666.5862666278867);
  approx(women.low, -85.08332849590794);
  approx(women.high, 5488.5151503849);
  assert.equal(women.verdict, "cross");
  assert.equal(JSON.stringify(primary), original);
});

test("break-even absorbs machine noise only, preserving losses and small gains", () => {
  const row = { difference: 0.1, ci_low: 0.1, ci_high: 0.2 };
  const equal = economics(row, 10_000_000, 0.3, 3);
  assert.equal(equal.net, 0);
  assert.equal(equal.low, 0);
  assert.equal(equal.verdict, "cross");
  const upper = economics(row, 10_000_000, 0.6, 3);
  assert.equal(upper.high, 0);
  assert.equal(upper.verdict, "cross");
  assert.equal(economics(row, 1, 0.6001, 3).verdict, "below");
  const tinyGain = economics(row, 1, 0.2999, 3);
  assert.equal(tinyGain.verdict, "above");
  approx(tinyGain.net, 0.0001);
  const negative = economics({ difference: -0.001, ci_low: -0.002, ci_high: -0.0001 }, 10000, 0, 1);
  assert.equal(negative.purchasers, -10);
  assert.equal(negative.net, -10);
  assert.equal(negative.breakeven, 0);
  assert.equal(negative.verdict, "below");
});

test("per-assignment and per-purchaser input limits, precision and types are enforced", () => {
  const row = primary[0];
  assert.equal(economics(row, 1, 0, 0.01).expense, 0);
  assert.equal(economics(row, 10_000_000, 100, 10_000).expense, 1_000_000_000);
  approx(economics(row, 1, 0.0003, 0.29).breakeven, 3 / 0.29);
  for (const n of [0, -1, 1.5, 10_000_001, "10", NaN, Infinity]) {
    assert.throws(() => economics(row, n, 0.02, 15), RangeError);
  }
  for (const cost of [-0.001, 100.0001, 0.00001, 0.01234, "", null, NaN, Infinity]) {
    assert.throws(() => economics(row, 1, cost, 15), RangeError);
  }
  for (const margin of [-1, 0, 0.001, 0.019, 10000.01, "10", undefined, NaN, Infinity]) {
    assert.throws(() => economics(row, 1, 0.02, margin), RangeError);
  }
  for (const invalid of [{ difference: NaN }, { ci_low: 1 }, { ci_high: 2 }, { ci_low: -2 }]) {
    assert.throws(() => economics({ ...row, ...invalid }, 1, 0, 15), RangeError);
  }
});

test("the planning example preserves distinct arm powers and original probability units", () => {
  assert.deepEqual(plan(data, 0.01, 0.001, 0.8), {
    perArm: 197509, total: 592527,
    arms: [
      { treatment: "Mens E-Mail", power: 0.110133898852, mde: 0.00319819767949 },
      { treatment: "Womens E-Mail", power: 0.110280684461, mde: 0.00319518566768 },
    ],
  });
});

test("all 18 equal-allocation scenarios match the 18 power and 12 MDE rows", () => {
  const source = JSON.stringify(data);
  const overall = rows => rows.filter(r => r.population === "Overall").reverse();
  const power = overall(data.power);
  const mde = overall(data.mde);
  const required = [...data.required].reverse();
  assert.deepEqual([power.length, mde.length, required.length], [18, 12, 18]);
  for (const base of settings.baseline_rates) {
    for (const delta of settings.effects) {
      for (const target of settings.powers) {
        const found = plan({ power, mde, required }, base, delta, target);
        assert.deepEqual(found, plan(data, base, delta, target));
        const sizes = required.find(r => r.baseline_scenario === base &&
          r.delta_scenario === delta && r.target_power === target);
        assert.equal(found.perArm, sizes.n_per_arm_equal);
        assert.equal(found.total, sizes.n_three_arms_equal);
        assert.equal(found.total, 3 * found.perArm);
        assert.deepEqual(found.arms.map(a => a.treatment), settings.groups.slice(0, 2));
        for (const arm of found.arms) {
          const expected = r => r.treatment === arm.treatment && r.baseline_scenario === base;
          assert.equal(arm.power, power.find(r => expected(r) && r.delta_scenario === delta).power_approx);
          assert.equal(arm.mde, mde.find(r => expected(r) && r.target_power === target).mde_probability);
        }
      }
    }
  }
  assert.equal(JSON.stringify(data), source);
});

test("missing, duplicate, invalid and off-grid planning scenarios fail explicitly", () => {
  const lookup = input => plan(input, 0.005, 0.001, 0.8);
  for (const key of ["power", "mde", "required"]) {
    const rows = data[key];
    assert.throws(() => lookup({ ...data, [key]: rows.slice(1) }), RangeError);
    assert.throws(() => lookup({ ...data, [key]: [...rows, rows[0]] }), RangeError);
    const broken = { ...rows[0], power_approx: 12, mde_probability: -2, n_three_arms_equal: 0 };
    assert.throws(() => lookup({ ...data, [key]: [broken, ...rows.slice(1)] }), RangeError);
  }
  for (const args of [[1, 0.001, 0.8], [0.01, 0.004, 0.8], [0.01, 0.001, 0.85], ["0.01", 0.001, 0.8]]) {
    assert.throws(() => plan(data, ...args), RangeError);
  }
});
