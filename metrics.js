/* Display calculations only. The published estimates and planning tables stay fixed. */
(function () {
  "use strict";

  function status(low, high, threshold) {
    if (![low, high, threshold].every(Number.isFinite) || low > high) {
      throw new RangeError("Expected ordered finite endpoints and a finite threshold");
    }
    if (low > threshold) return "above";
    if (high < threshold) return "below";
    return "cross"; // Touching either endpoint also counts as unresolved.
  }

  function validAmount(value, max, scale) {
    return Number.isFinite(value) && value >= 0 && value <= max &&
      Math.round(value * scale) / scale === value;
  }

  // n is the number assigned to one proposed campaign. All money inputs are USD.
  function economics(row, n, cost, margin) {
    if (!Number.isInteger(n) || n < 1 || n > 10_000_000 ||
        !validAmount(cost, 100, 10_000) || !validAmount(margin, 10_000, 100) || margin === 0) {
      throw new RangeError("Invalid assignments, contact cost or contribution per purchaser");
    }
    const { difference, ci_low: lower, ci_high: upper } = row;
    if (status(lower, upper, difference) !== "cross" || lower < -1 || upper > 1) {
      throw new RangeError("Expected a purchase probability difference inside its interval");
    }

    // Remove multiplication noise at exact break-even before scaling by audience size.
    // Never round the purchase rate or the monetary result to display precision here.
    function contribution(rate) {
      const value = rate * margin;
      const gap = value - cost;
      const tolerance = 2 * Number.EPSILON * Math.max(Math.abs(value), cost);
      return Math.abs(gap) <= tolerance ? 0 : n * gap;
    }

    const low = contribution(lower);
    const high = contribution(upper);
    const purchasers = n * difference;
    return {
      purchasers,
      gross: purchasers * margin,
      expense: n * cost,
      net: contribution(difference),
      low, high,
      breakeven: cost / margin * 10_000, // additional purchasers per 10,000 assignments
      verdict: status(low, high, 0),
    };
  }

  // Expected counts can be fractional, especially at small audience sizes.
  function expectedBuyers(value) {
    if (!Number.isFinite(value)) throw new RangeError("Expected a finite purchaser count");
    const options = value !== 0 && Math.abs(value) < 1 ?
      { maximumSignificantDigits: 3 } :
      { minimumFractionDigits: 2, maximumFractionDigits: 2 };
    return value.toLocaleString("en-US", options);
  }

  function one(rows, match) {
    const found = rows.filter(match);
    if (found.length !== 1) throw new RangeError("Missing or ambiguous planning scenario");
    return found[0];
  }

  // Inputs are probabilities. Each selector addresses a different axis of the audit.
  // Power uses the historical arm sizes. Required n assumes three equal-sized arms.
  function plan(data, base, delta, power) {
    if (![base, delta, power].every(p => Number.isFinite(p) && p > 0 && p < 1)) {
      throw new RangeError("Expected positive probabilities below one");
    }
    const selected = one(data.required, r =>
      r.baseline_scenario === base && r.delta_scenario === delta && r.target_power === power);
    const { n_per_arm_equal: perArm, n_three_arms_equal: total } = selected;
    if (!Number.isSafeInteger(perArm) || perArm <= 0 ||
        !Number.isSafeInteger(total) || total !== 3 * perArm) {
      throw new RangeError("Inconsistent three-arm sample sizes");
    }
    const arms = ["Mens E-Mail", "Womens E-Mail"].map(treatment => {
      const relevant = r => r.population === "Overall" &&
        r.treatment === treatment && r.baseline_scenario === base;
      const actual = one(data.power, r => relevant(r) && r.delta_scenario === delta);
      const minimum = one(data.mde, r => relevant(r) && r.target_power === power);
      const p = actual.power_approx;
      const mde = minimum.mde_probability;
      if (!Number.isFinite(p) || p < 0 || p > 1 ||
          !Number.isFinite(mde) || mde <= 0 || mde > 1) {
        throw new RangeError("Invalid power or detectable effect");
      }
      return { treatment, power: p, mde };
    });
    return { perArm, total, arms };
  }

  const api = Object.freeze({ status, economics, plan, expectedBuyers });
  if (typeof module === "object" && module.exports) module.exports = api;
  else globalThis.HillMetrics = api;
})();
