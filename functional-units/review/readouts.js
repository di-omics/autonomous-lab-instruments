globalThis.WorkcellReadouts = (() => {
  "use strict";

  const isCount = value => Number.isSafeInteger(value) && value >= 0;

  function columnSums(table) {
    const readings = [];
    for (let index = 1; index < table.columns.length; index++) {
      const column = table.columns[index];
      if (typeof column !== "string" || !table.rows.every(row => isCount(row[index]))) continue;
      const sum = table.rows.reduce((total, row) => total + row[index], 0);
      if (!isCount(sum)) continue;
      readings.push({
        id: `column-${index}`, label: `Sum ${column}`, value: `${sum} shown counts`,
        detail: `${table.rows.length} displayed feature rows contributed to the sum.`
      });
    }
    return readings;
  }

  function eventFractions(table) {
    const numerator = table.columns.indexOf("Amber events");
    const denominator = table.columns.indexOf("Parent events");
    const readings = [];
    table.rows.forEach((row, index) => {
      const parent = row[0];
      const amber = row[numerator];
      const total = row[denominator];
      if (typeof parent !== "string" || !isCount(amber) || !isCount(total) || !total || amber > total) return;
      readings.push({
        id: `parent-${index}`, label: `Amber fraction · ${parent}`,
        value: `${(100 * amber / total).toFixed(1)}%`,
        detail: `${amber} amber events / ${total} parent events (${parent}).`
      });
    });
    return readings;
  }

  function comparePanel({ counts, rule }) {
    if (!counts || !rule) return [];
    const { methodA, methodB, labels } = counts;
    const { minimumCorrect, minimumLead } = rule;
    if (![methodA, methodB, labels, minimumCorrect, minimumLead].every(isCount) || !labels ||
        Math.max(methodA, methodB, minimumCorrect) > labels || !minimumLead) return [];
    const result = globalThis.compareOpticalCounts(counts, rule);
    const values = { "method-a": "Method A", "method-b": "Method B", "no-preference": "No preference" };
    const margin = Math.abs(methodA - methodB);
    return [{
      id: "compare", label: "Compare method counts", value: values[result],
      detail: `A matched ${methodA}/${labels}, B matched ${methodB}/${labels}. Margin of ${margin} ${margin === 1 ? "label" : "labels"}. The rule requires ${minimumCorrect} matches and a lead of ${minimumLead}.`
    }];
  }

  // A trace can replay a reading from its observed payload alone.
  function readings(cell, evidence) {
    if (!evidence || evidence.status === "missing") return [];
    if ((!cell || cell === "screen") && evidence.counts) return comparePanel(evidence);
    const table = evidence.table;
    if (!Array.isArray(table?.columns) || !Array.isArray(table.rows) ||
        !table.rows.length || !table.rows.every(Array.isArray)) return [];
    if ((!cell || cell === "genomics") && table.columns[0] === "Feature") return columnSums(table);
    if ((!cell || cell === "flow") && table.columns[0] === "Parent population") return eventFractions(table);
    return [];
  }

  function options(cell, evidence) {
    return readings(cell, evidence).map(({ id, label }) => ({ id, label }));
  }

  function compute(cell, evidence, optionId) {
    const reading = readings(cell, evidence).find(item => item.id === optionId);
    if (!reading) return null;
    const { label, value, detail } = reading;
    return { label, value, detail };
  }

  return Object.freeze({ options, compute });
})();
