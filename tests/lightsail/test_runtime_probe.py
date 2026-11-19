"""Execute the DB probe's endpoint guards with fake drivers; no database/network."""
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]
HARNESS = r"""
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const [sourcePath, expectedHost, actualHost] = process.argv.slice(1);
const messages = [];
let connects = 0;
const fakeProcess = {
  env: { DB_URL: `postgresql://cybersim_app:synthetic-only@${actualHost}/cybersim_lightsail_test`, DB_TLS_MODE: 'verify-full' },
  argv: ['node', '-', expectedHost], cwd: () => '/app', exitCode: 0,
};
class Client {
  async connect() { connects += 1; throw { code: '28P01', message: 'SYNTHETIC-SECRET-MUST-STAY-HIDDEN' }; }
  async end() {}
}
function appRequire(name) {
  if (name === 'pg') return { Client };
  if (name === './src/databaseConfig') return {
    databaseUrl: value => new URL(value),
    createDatabaseConfig: () => ({ connection: {} }),
  };
  throw new Error('Unexpected app module');
}
const context = {
  require: name => {
    if (name === 'node:assert/strict') return assert;
    if (name === 'node:module') return { createRequire: () => appRequire };
    throw new Error('Unexpected module');
  },
  process: fakeProcess,
  console: { log: (...v) => messages.push(v.join(' ')), error: (...v) => messages.push(v.join(' ')) },
};
(async () => {
  let rejected = false;
  try { await vm.runInNewContext(fs.readFileSync(sourcePath, 'utf8'), context); }
  catch (_) { rejected = true; }
  console.log(JSON.stringify({ rejected, connects, messages, exitCode: fakeProcess.exitCode }));
})();
"""


class RuntimeProbeEndpoint(unittest.TestCase):
    def probe(self, expected, actual):
        result = subprocess.run(
            ["node", "-e", HARNESS, str(ROOT / "scripts/lightsail/probe-runtime-db.cjs"), expected, actual],
            check=True, capture_output=True, text=True,
        )
        self.assertNotIn("SYNTHETIC-SECRET-MUST-STAY-HIDDEN", result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_recreated_trial_endpoints_reach_driver_and_auth_errors_stay_safe(self):
        for label in ("new123", "replacement456"):
            host = f"cybersim-lightsail-test.{label}.us-east-1.rds.amazonaws.com"
            result = self.probe(host, host)
            self.assertFalse(result["rejected"])
            self.assertEqual(result["connects"], 1)
            self.assertEqual(result["exitCode"], 1)
            self.assertTrue(any("direct pg connection: 28P01" in m for m in result["messages"]))

    def test_mismatched_or_nontrial_metadata_never_reaches_driver(self):
        trial = "cybersim-lightsail-test.new123.us-east-1.rds.amazonaws.com"
        for expected, actual in (
            (trial, "cybersim-lightsail-test.old456.us-east-1.rds.amazonaws.com"),
            ("production.example.invalid", "production.example.invalid"),
        ):
            result = self.probe(expected, actual)
            self.assertTrue(result["rejected"])
            self.assertEqual(result["connects"], 0)


if __name__ == "__main__":
    unittest.main()
